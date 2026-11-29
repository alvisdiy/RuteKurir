import uuid

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.manifests import get_owned_manifest
from app.api.packages import _get_owned_package
from app.core.database import get_db
from app.core.geo import make_point
from app.models.delivery_stop import DeliveryStop
from app.models.package import Package
from app.models.user import User
from app.schemas.package import PackageRead
from app.schemas.stops import (
    ConfirmLocationRequest,
    DeliveryStopRead,
    GeocodingCandidateRead,
    PackageValidationItem,
    ValidateAddressesRequest,
    ValidateAddressesResponse,
)
from app.core.config import settings
from app.services.geocoding import (
    GeocodingAdapter,
    GeocodingConfigurationError,
    GoogleGeocodingAdapter,
    NominatimGeocodingAdapter,
    OrsGeocodingAdapter,
)
from app.services.stops import group_manifest_packages_into_stops

router = APIRouter(tags=["stops"])


def get_geocoding_adapter() -> GeocodingAdapter:
    provider = settings.geocoding_provider.strip().lower()
    if provider == "google":
        return GoogleGeocodingAdapter()
    if provider == "ors":
        return OrsGeocodingAdapter()
    return NominatimGeocodingAdapter()


def _serialize_stops(
    db: Session, manifest_id: uuid.UUID, stops: list[DeliveryStop]
) -> list[DeliveryStopRead]:
    counts = dict(
        db.execute(
            select(Package.delivery_stop_id, func.count(Package.id))
            .where(
                Package.manifest_id == manifest_id,
                Package.delivery_stop_id.is_not(None),
            )
            .group_by(Package.delivery_stop_id)
        ).all()
    )
    return [
        DeliveryStopRead.from_orm_model(stop, package_count=int(counts.get(stop.id, 0)))
        for stop in stops
    ]


@router.get(
    "/api/manifests/{manifest_id}/stops",
    response_model=list[DeliveryStopRead],
)
def list_manifest_stops(
    manifest_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DeliveryStopRead]:
    get_owned_manifest(db, manifest_id, current_user.id)
    stops = list(
        db.scalars(
            select(DeliveryStop)
            .where(DeliveryStop.manifest_id == manifest_id)
            .order_by(DeliveryStop.created_at.asc())
        ).all()
    )
    return _serialize_stops(db, manifest_id, stops)


@router.post(
    "/api/manifests/{manifest_id}/validate-addresses",
    response_model=ValidateAddressesResponse,
)
def validate_manifest_addresses(
    manifest_id: uuid.UUID,
    payload: ValidateAddressesRequest = Body(default_factory=ValidateAddressesRequest),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    geocoder: GeocodingAdapter = Depends(get_geocoding_adapter),
) -> ValidateAddressesResponse:
    get_owned_manifest(db, manifest_id, current_user.id)

    stmt = select(Package).where(Package.manifest_id == manifest_id)
    if payload.package_ids:
        stmt = stmt.where(Package.id.in_(payload.package_ids))
    elif not payload.revalidate:
        stmt = stmt.where(Package.location.is_(None))
    stmt = stmt.order_by(Package.created_at.asc())

    packages = list(db.scalars(stmt).all())
    results: list[PackageValidationItem] = []

    for pkg in packages:
        try:
            geo = geocoder.geocode(pkg.address_text)
        except GeocodingConfigurationError as exc:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

        if (
            geo.status == "valid"
            and geo.latitude is not None
            and geo.longitude is not None
        ):
            pkg.normalized_address = geo.normalized_address or pkg.address_text
            pkg.location = make_point(geo.latitude, geo.longitude)

        results.append(
            PackageValidationItem(
                package_id=pkg.id,
                status=geo.status,
                provider=geo.provider,
                normalized_address=geo.normalized_address,
                latitude=geo.latitude,
                longitude=geo.longitude,
                candidates=[
                    GeocodingCandidateRead(
                        formatted_address=c.formatted_address,
                        latitude=c.latitude,
                        longitude=c.longitude,
                        place_id=c.place_id,
                        location_type=c.location_type,
                    )
                    for c in geo.candidates
                ],
                error_message=geo.error_message,
            )
        )

    stops = group_manifest_packages_into_stops(db, manifest_id)
    db.commit()

    return ValidateAddressesResponse(
        manifest_id=manifest_id,
        results=results,
        stops=_serialize_stops(db, manifest_id, stops),
    )


@router.post(
    "/api/packages/{package_id}/confirm-location",
    response_model=PackageRead,
)
def confirm_package_location(
    package_id: uuid.UUID,
    payload: ConfirmLocationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PackageRead:
    package = _get_owned_package(db, package_id, current_user.id)
    package.normalized_address = payload.normalized_address
    package.location = make_point(payload.latitude, payload.longitude)

    group_manifest_packages_into_stops(db, package.manifest_id)
    db.commit()
    db.refresh(package)
    return PackageRead.from_orm_model(package)
