import csv
import io
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.manifests import get_owned_manifest
from app.core.database import get_db
from app.models.delivery_stop import DeliveryStop
from app.models.manifest import Manifest
from app.models.package import Package
from app.models.user import User
from app.schemas.package import (
    BulkPackageCreate,
    PackageCreate,
    PackageRead,
    PackageStatusUpdate,
    PackageUpdate,
)

router = APIRouter(tags=["packages"])
MAX_CSV_BYTES = 2 * 1024 * 1024


def _get_owned_package(
    db: Session, package_id: uuid.UUID, user_id: uuid.UUID
) -> Package:
    package = db.scalar(
        select(Package)
        .join(Manifest, Package.manifest_id == Manifest.id)
        .where(Package.id == package_id, Manifest.user_id == user_id)
    )
    if package is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Package not found"
        )
    return package


def _check_duplicate_tracking(
    db: Session,
    manifest_id: uuid.UUID,
    tracking_number: str | None,
    exclude_package_id: uuid.UUID | None = None,
) -> None:
    if tracking_number is None:
        return
    stmt = select(Package).where(
        Package.manifest_id == manifest_id,
        Package.tracking_number == tracking_number,
    )
    if exclude_package_id is not None:
        stmt = stmt.where(Package.id != exclude_package_id)
    if db.scalar(stmt) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Tracking number already exists in this manifest",
        )


def _sync_delivery_stop_status(db: Session, delivery_stop_id: uuid.UUID | None) -> None:
    if delivery_stop_id is None:
        return
    stop = db.get(DeliveryStop, delivery_stop_id)
    if stop is None:
        return
    statuses = list(
        db.scalars(
            select(Package.delivery_status).where(
                Package.delivery_stop_id == delivery_stop_id
            )
        ).all()
    )
    if not statuses:
        return
    if all(s == "delivered" for s in statuses):
        stop.stop_status = "completed"
    elif any(s == "pending" for s in statuses):
        stop.stop_status = (
            "in_progress"
            if any(s in ("delivered", "failed") for s in statuses)
            else "pending"
        )
    else:
        stop.stop_status = "failed"


@router.get(
    "/api/manifests/{manifest_id}/packages", response_model=list[PackageRead]
)
def list_manifest_packages(
    manifest_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PackageRead]:
    get_owned_manifest(db, manifest_id, current_user.id)
    packages = db.scalars(
        select(Package)
        .where(Package.manifest_id == manifest_id)
        .order_by(Package.created_at.asc())
    ).all()
    return [PackageRead.from_orm_model(pkg) for pkg in packages]


@router.post(
    "/api/manifests/{manifest_id}/packages",
    response_model=PackageRead,
    status_code=status.HTTP_201_CREATED,
)
def create_package(
    manifest_id: uuid.UUID,
    payload: PackageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PackageRead:
    get_owned_manifest(db, manifest_id, current_user.id)
    _check_duplicate_tracking(db, manifest_id, payload.tracking_number)

    package = Package(
        manifest_id=manifest_id,
        recipient_name=payload.recipient_name,
        tracking_number=payload.tracking_number,
        address_text=payload.address_text,
        source=payload.source,
    )
    db.add(package)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate tracking number or invalid package reference",
        ) from exc
    db.refresh(package)
    return PackageRead.from_orm_model(package)


@router.post(
    "/api/manifests/{manifest_id}/packages/bulk",
    response_model=list[PackageRead],
    status_code=status.HTTP_201_CREATED,
)
def bulk_create_packages(
    manifest_id: uuid.UUID,
    payload: BulkPackageCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PackageRead]:
    get_owned_manifest(db, manifest_id, current_user.id)
    created: list[Package] = []
    seen_tracking: set[str] = set()

    for item in payload.items:
        if item.tracking_number is not None:
            if item.tracking_number in seen_tracking:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Duplicate tracking number in payload: {item.tracking_number}",
                )
            seen_tracking.add(item.tracking_number)
            _check_duplicate_tracking(db, manifest_id, item.tracking_number)

        pkg = Package(
            manifest_id=manifest_id,
            recipient_name=item.recipient_name,
            tracking_number=item.tracking_number,
            address_text=item.address_text,
            source="bulk",
        )
        db.add(pkg)
        created.append(pkg)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate tracking number in manifest",
        ) from exc
    for pkg in created:
        db.refresh(pkg)
    return [PackageRead.from_orm_model(pkg) for pkg in created]


@router.post(
    "/api/manifests/{manifest_id}/packages/import",
    response_model=list[PackageRead],
    status_code=status.HTTP_201_CREATED,
)
async def import_packages_csv(
    manifest_id: uuid.UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PackageRead]:
    get_owned_manifest(db, manifest_id, current_user.id)
    filename = (file.filename or "").lower()
    if not filename.endswith(".csv") and file.content_type not in (
        "text/csv",
        "application/csv",
        "application/vnd.ms-excel",
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File must be a CSV",
        )

    raw = await file.read()
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="CSV file exceeds 2 MB limit",
        )

    try:
        text_content = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded",
        ) from exc

    reader = csv.DictReader(io.StringIO(text_content))
    if not reader.fieldnames:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV header row is missing",
        )

    created: list[Package] = []
    seen_tracking: set[str] = set()
    for idx, row in enumerate(reader, start=2):
        recipient = (
            row.get("recipient_name") or row.get("penerima") or ""
        ).strip()
        address = (row.get("address_text") or row.get("alamat") or "").strip()
        tracking = (
            row.get("tracking_number") or row.get("resi") or ""
        ).strip() or None

        if not recipient or not address:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Row {idx}: recipient_name and address_text are required",
            )
        if tracking is not None:
            if tracking in seen_tracking:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Row {idx}: duplicate tracking_number {tracking}",
                )
            seen_tracking.add(tracking)
            _check_duplicate_tracking(db, manifest_id, tracking)

        pkg = Package(
            manifest_id=manifest_id,
            recipient_name=recipient,
            tracking_number=tracking,
            address_text=address,
            source="csv",
        )
        db.add(pkg)
        created.append(pkg)

    if not created:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV contains no package rows",
        )

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate tracking number in manifest",
        ) from exc
    for pkg in created:
        db.refresh(pkg)
    return [PackageRead.from_orm_model(pkg) for pkg in created]


@router.get("/api/packages/{package_id}", response_model=PackageRead)
def get_package(
    package_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PackageRead:
    package = _get_owned_package(db, package_id, current_user.id)
    return PackageRead.from_orm_model(package)


@router.put("/api/packages/{package_id}", response_model=PackageRead)
def update_package(
    package_id: uuid.UUID,
    payload: PackageUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PackageRead:
    package = _get_owned_package(db, package_id, current_user.id)
    updates = payload.model_dump(exclude_unset=True)

    if "tracking_number" in updates:
        _check_duplicate_tracking(
            db,
            package.manifest_id,
            updates["tracking_number"],
            exclude_package_id=package.id,
        )
        package.tracking_number = updates["tracking_number"]
    if "recipient_name" in updates and updates["recipient_name"] is not None:
        package.recipient_name = updates["recipient_name"]
    if (
        "address_text" in updates
        and updates["address_text"] is not None
        and updates["address_text"] != package.address_text
    ):
        package.address_text = updates["address_text"]
        package.normalized_address = None
        package.location = None
        package.delivery_stop_id = None
    if "delivery_status" in updates and updates["delivery_status"] is not None:
        package.delivery_status = updates["delivery_status"]
    if "failure_note" in updates:
        package.failure_note = updates["failure_note"]

    _sync_delivery_stop_status(db, package.delivery_stop_id)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate tracking number or invalid package update",
        ) from exc
    db.refresh(package)
    return PackageRead.from_orm_model(package)


@router.post("/api/packages/{package_id}/status", response_model=PackageRead)
def update_package_status(
    package_id: uuid.UUID,
    payload: PackageStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PackageRead:
    package = _get_owned_package(db, package_id, current_user.id)
    package.delivery_status = payload.delivery_status
    package.failure_note = (
        payload.failure_note if payload.delivery_status == "failed" else None
    )
    _sync_delivery_stop_status(db, package.delivery_stop_id)
    db.commit()
    db.refresh(package)
    return PackageRead.from_orm_model(package)


@router.delete("/api/packages/{package_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_package(
    package_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    package = _get_owned_package(db, package_id, current_user.id)
    db.delete(package)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
