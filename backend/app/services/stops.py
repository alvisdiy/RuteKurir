import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.delivery_stop import DeliveryStop
from app.models.package import Package


def normalize_address_key(address: str) -> str:
    """Produce a deterministic grouping key for a destination address."""
    collapsed = re.sub(r"\s+", " ", address.strip().lower())
    return collapsed[:255]


def group_manifest_packages_into_stops(
    db: Session, manifest_id: uuid.UUID
) -> list[DeliveryStop]:
    """Group all geocoded packages in a manifest into DeliveryStop records.

    Packages without coordinates (`location is None`) are excluded from grouping
    and remain unassigned (`delivery_stop_id = None`). Existing completed/failed
    stops are preserved.
    """
    packages = list(
        db.scalars(
            select(Package)
            .where(Package.manifest_id == manifest_id)
            .order_by(Package.created_at.asc())
        ).all()
    )

    existing_stops = list(
        db.scalars(
            select(DeliveryStop).where(DeliveryStop.manifest_id == manifest_id)
        ).all()
    )
    stops_by_key: dict[str, DeliveryStop] = {
        stop.address_key: stop for stop in existing_stops
    }

    referenced_stop_ids: set[uuid.UUID] = set()

    for pkg in packages:
        if pkg.location is None:
            pkg.delivery_stop_id = None
            continue

        display_address = pkg.normalized_address or pkg.address_text
        key = normalize_address_key(display_address)

        stop = stops_by_key.get(key)
        if stop is None:
            stop = DeliveryStop(
                manifest_id=manifest_id,
                address_key=key,
                address_text=display_address,
                location=pkg.location,
                stop_status="pending",
            )
            db.add(stop)
            db.flush()
            stops_by_key[key] = stop

        pkg.delivery_stop_id = stop.id
        referenced_stop_ids.add(stop.id)

    for stop in existing_stops:
        if stop.id not in referenced_stop_ids and stop.stop_status == "pending":
            db.delete(stop)

    db.flush()
    return list(
        db.scalars(
            select(DeliveryStop)
            .where(DeliveryStop.manifest_id == manifest_id)
            .order_by(DeliveryStop.created_at.asc())
        ).all()
    )
