import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.depot import Depot
from app.models.manifest import Manifest
from app.models.user import User
from app.schemas.manifest import ManifestCreate, ManifestRead, ManifestUpdate

router = APIRouter(prefix="/api/manifests", tags=["manifests"])


def get_owned_manifest(
    db: Session, manifest_id: uuid.UUID, user_id: uuid.UUID
) -> Manifest:
    manifest = db.scalar(
        select(Manifest).where(
            Manifest.id == manifest_id, Manifest.user_id == user_id
        )
    )
    if manifest is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Manifest not found"
        )
    return manifest


def _validate_owned_depot(
    db: Session, depot_id: uuid.UUID | None, user_id: uuid.UUID
) -> None:
    if depot_id is None:
        return
    depot = db.scalar(
        select(Depot).where(Depot.id == depot_id, Depot.user_id == user_id)
    )
    if depot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Depot not found"
        )


@router.get("", response_model=list[ManifestRead])
def list_manifests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Manifest]:
    return list(
        db.scalars(
            select(Manifest)
            .where(Manifest.user_id == current_user.id)
            .order_by(Manifest.manifest_date.desc(), Manifest.created_at.desc())
        ).all()
    )


@router.post("", response_model=ManifestRead, status_code=status.HTTP_201_CREATED)
def create_manifest(
    payload: ManifestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Manifest:
    _validate_owned_depot(db, payload.depot_id, current_user.id)
    manifest = Manifest(
        user_id=current_user.id,
        depot_id=payload.depot_id,
        manifest_date=payload.manifest_date,
        status=payload.status,
        return_to_depot=payload.return_to_depot,
    )
    db.add(manifest)
    db.commit()
    db.refresh(manifest)
    return manifest


@router.get("/{manifest_id}", response_model=ManifestRead)
def get_manifest(
    manifest_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Manifest:
    return get_owned_manifest(db, manifest_id, current_user.id)


@router.put("/{manifest_id}", response_model=ManifestRead)
def update_manifest(
    manifest_id: uuid.UUID,
    payload: ManifestUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Manifest:
    manifest = get_owned_manifest(db, manifest_id, current_user.id)
    updates = payload.model_dump(exclude_unset=True)

    if "depot_id" in updates:
        _validate_owned_depot(db, updates["depot_id"], current_user.id)
        manifest.depot_id = updates["depot_id"]
    if "manifest_date" in updates and updates["manifest_date"] is not None:
        manifest.manifest_date = updates["manifest_date"]
    if "status" in updates and updates["status"] is not None:
        manifest.status = updates["status"]
    if "return_to_depot" in updates and updates["return_to_depot"] is not None:
        manifest.return_to_depot = updates["return_to_depot"]

    db.commit()
    db.refresh(manifest)
    return manifest


@router.delete("/{manifest_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_manifest(
    manifest_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    manifest = get_owned_manifest(db, manifest_id, current_user.id)
    db.delete(manifest)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
