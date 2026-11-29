import math
import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.geo import extract_lat_lng
from app.models.delivery_stop import DeliveryStop
from app.models.package import Package

# Two geocoded pins closer than this are treated as the same delivery stop
# (same building / complex), even when their address text differs. Pins
# farther apart stay separate stops even when the address text matches
# (e.g. the same street address geocoded in two different districts).
STOP_GROUP_RADIUS_METERS = 100.0

_EARTH_RADIUS_METERS = 6_371_000.0


def normalize_address_key(address: str) -> str:
    """Produce a deterministic grouping key for a destination address."""
    collapsed = re.sub(r"\s+", " ", address.strip().lower())
    return collapsed[:255]


def haversine_meters(
    lat1: float, lng1: float, lat2: float, lng2: float
) -> float:
    """Great-circle distance in meters between two WGS84 points.

    Used only to decide whether two geocoded pins are the same stop;
    route distances/durations still come from the routing provider.
    """
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = (
        math.sin(dphi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    )
    return 2 * _EARTH_RADIUS_METERS * math.asin(math.sqrt(a))


def _find_matching_stop(
    stops: list[DeliveryStop],
    address_key: str,
    latitude: float | None,
    longitude: float | None,
) -> DeliveryStop | None:
    """Find the stop a geocoded package belongs to, if one already exists.

    Coordinate proximity wins over address text: the nearest stop within
    STOP_GROUP_RADIUS_METERS matches regardless of its text. A stop with
    the same address key only matches when it has no location yet (legacy
    rows) or when coordinates are unavailable; the same text at a clearly
    different location is a different stop.
    """
    if latitude is not None and longitude is not None:
        nearest: DeliveryStop | None = None
        nearest_distance = STOP_GROUP_RADIUS_METERS
        for stop in stops:
            stop_lat, stop_lng = extract_lat_lng(stop.location)
            if stop_lat is None or stop_lng is None:
                continue
            distance = haversine_meters(latitude, longitude, stop_lat, stop_lng)
            if distance <= nearest_distance:
                nearest = stop
                nearest_distance = distance
        if nearest is not None:
            return nearest

    for stop in stops:
        if stop.address_key == address_key and stop.location is None:
            return stop
    return None


def _unique_address_key(
    base_key: str, taken_keys: set[str], latitude: float | None, longitude: float | None
) -> str:
    """Keep address_key unique per manifest (DB unique constraint).

    Distinct places can share one normalized address text, so a new stop
    whose text key is already taken gets a coordinate suffix.
    """
    if base_key not in taken_keys:
        return base_key
    if latitude is not None and longitude is not None:
        suffix = f" @ {latitude:.5f},{longitude:.5f}"
    else:
        suffix = " #2"
    candidate = base_key[: 255 - len(suffix)] + suffix
    counter = 2
    while candidate in taken_keys:
        counter += 1
        tail = f" #{counter}"
        candidate = base_key[: 255 - len(tail)] + tail
    return candidate


def group_manifest_packages_into_stops(
    db: Session, manifest_id: uuid.UUID
) -> list[DeliveryStop]:
    """Group all geocoded packages in a manifest into DeliveryStop records.

    Grouping is primarily by geocoded location: packages whose pins fall
    within STOP_GROUP_RADIUS_METERS of an existing stop join that stop,
    even if their address text is spelled differently. Packages without
    coordinates (`location is None`) are excluded from grouping and remain
    unassigned (`delivery_stop_id = None`). Existing completed/failed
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
    all_stops: list[DeliveryStop] = list(existing_stops)
    taken_keys: set[str] = {stop.address_key for stop in existing_stops}

    referenced_stop_ids: set[uuid.UUID] = set()

    for pkg in packages:
        if pkg.location is None:
            pkg.delivery_stop_id = None
            continue

        pkg_lat, pkg_lng = extract_lat_lng(pkg.location)
        display_address = pkg.normalized_address or pkg.address_text
        key = normalize_address_key(display_address)

        stop = _find_matching_stop(all_stops, key, pkg_lat, pkg_lng)
        if stop is None:
            stop = DeliveryStop(
                manifest_id=manifest_id,
                address_key=_unique_address_key(key, taken_keys, pkg_lat, pkg_lng),
                address_text=display_address,
                location=pkg.location,
                stop_status="pending",
            )
            db.add(stop)
            db.flush()
            all_stops.append(stop)
            taken_keys.add(stop.address_key)
        elif stop.location is None:
            stop.location = pkg.location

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
