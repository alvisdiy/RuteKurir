import uuid
from datetime import date

import pytest

from app.core.database import SessionLocal, check_database_health
from app.core.geo import make_point
from app.models import Manifest, Package, User
from app.services.stops import (
    STOP_GROUP_RADIUS_METERS,
    group_manifest_packages_into_stops,
    haversine_meters,
)


def _pg_available() -> bool:
    db_status, postgis_status = check_database_health()
    return db_status == "connected" and postgis_status == "available"


requires_postgres = pytest.mark.skipif(
    not _pg_available(),
    reason="PostgreSQL + PostGIS is not running locally (start via `docker compose up -d db`).",
)

# Stasiun Gambir, Jakarta Pusat
GAMBIR = (-6.1767, 106.8307)


def test_haversine_meters_known_values() -> None:
    assert haversine_meters(*GAMBIR, *GAMBIR) == 0.0
    # Gambir -> Monas is roughly 430 m
    assert haversine_meters(*GAMBIR, -6.1754, 106.8271) == pytest.approx(430, abs=40)
    # 0.001 degrees of latitude is roughly 111 m
    assert haversine_meters(*GAMBIR, GAMBIR[0] + 0.001, GAMBIR[1]) == pytest.approx(
        111, abs=3
    )
    assert STOP_GROUP_RADIUS_METERS == 100.0


def _make_package(
    manifest_id: uuid.UUID,
    recipient: str,
    address_text: str,
    normalized_address: str | None,
    lat: float | None,
    lng: float | None,
) -> Package:
    return Package(
        manifest_id=manifest_id,
        recipient_name=recipient,
        address_text=address_text,
        normalized_address=normalized_address,
        location=make_point(lat, lng) if lat is not None and lng is not None else None,
        source="manual",
    )


@requires_postgres
def test_grouping_merges_different_text_within_radius() -> None:
    db = SessionLocal()
    user = User(email=f"grp-{uuid.uuid4()}@test.local", password_hash="hash")
    db.add(user)
    db.commit()
    db.refresh(user)
    try:
        manifest = Manifest(user_id=user.id, manifest_date=date(2026, 11, 29))
        db.add(manifest)
        db.commit()
        db.refresh(manifest)

        near_lat = GAMBIR[0] + 0.00027  # ~30 m north of the first pin
        p1 = _make_package(
            manifest.id, "Budi", "Stasiun Gambir, Jakarta Pusat",
            "Gambir, Jalan Medan Merdeka Timur, Jakarta Pusat", *GAMBIR,
        )
        p2 = _make_package(
            manifest.id, "Siti", "Stasiun Gambir Jakarta",
            "Stasiun Gambir, Gambir, Jakarta Pusat", near_lat, GAMBIR[1],
        )
        db.add_all([p1, p2])
        db.commit()

        stops = group_manifest_packages_into_stops(db, manifest.id)
        db.commit()
        assert len(stops) == 1
        db.refresh(p1)
        db.refresh(p2)
        assert p1.delivery_stop_id == stops[0].id
        assert p2.delivery_stop_id == stops[0].id
    finally:
        db.delete(user)
        db.commit()
        db.close()


@requires_postgres
def test_grouping_splits_same_text_far_apart_and_near_text_beyond_radius() -> None:
    db = SessionLocal()
    user = User(email=f"grp-{uuid.uuid4()}@test.local", password_hash="hash")
    db.add(user)
    db.commit()
    db.refresh(user)
    try:
        manifest = Manifest(user_id=user.id, manifest_date=date(2026, 11, 29))
        db.add(manifest)
        db.commit()
        db.refresh(manifest)

        # Same normalized text, pins ~2 km apart -> two different places.
        p1 = _make_package(
            manifest.id, "Budi", "Jl. Merdeka No. 1",
            "Jalan Merdeka No. 1, Jakarta", *GAMBIR,
        )
        p2 = _make_package(
            manifest.id, "Siti", "Jl. Merdeka No. 1",
            "Jalan Merdeka No. 1, Jakarta", GAMBIR[0] - 0.018, GAMBIR[1],
        )
        # Different text, pin ~550 m away -> beyond the grouping radius.
        p3 = _make_package(
            manifest.id, "Ani", "Monas, Jakarta Pusat",
            "Monumen Nasional, Jakarta Pusat", GAMBIR[0], GAMBIR[1] - 0.005,
        )
        # No coordinates -> never grouped.
        p4 = _make_package(
            manifest.id, "Joko", "Alamat belum jelas", None, None, None,
        )
        db.add_all([p1, p2, p3, p4])
        db.commit()

        stops = group_manifest_packages_into_stops(db, manifest.id)
        db.commit()
        assert len(stops) == 3
        assert len({s.address_key for s in stops}) == 3  # keys stay unique
        for pkg in (p1, p2, p3, p4):
            db.refresh(pkg)
        assert p1.delivery_stop_id != p2.delivery_stop_id
        assert p3.delivery_stop_id not in (p1.delivery_stop_id, p2.delivery_stop_id)
        assert p4.delivery_stop_id is None

        # Regrouping is stable: a second pass changes nothing.
        stops_again = group_manifest_packages_into_stops(db, manifest.id)
        db.commit()
        assert {s.id for s in stops_again} == {s.id for s in stops}
    finally:
        db.delete(user)
        db.commit()
        db.close()
