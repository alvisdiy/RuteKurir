import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.api.deps import get_current_user
from app.core.database import SessionLocal, check_database_health
from app.core.geo import extract_lat_lng, make_point
from app.main import app
from app.models import Base, DeliveryStop, Depot, Manifest, Package, User


def _pg_available() -> bool:
    db_status, postgis_status = check_database_health()
    return db_status == "connected" and postgis_status == "available"


requires_postgres = pytest.mark.skipif(
    not _pg_available(),
    reason="PostgreSQL + PostGIS is not running locally (start via `docker compose up -d db`).",
)


def test_core_models_registered_in_metadata() -> None:
    expected_tables = {"users", "depots", "manifests", "delivery_stops", "packages"}
    assert expected_tables.issubset(set(Base.metadata.tables.keys()))


def test_geo_roundtrip_wkt() -> None:
    point = make_point(-6.2088, 106.8456)
    lat, lng = extract_lat_lng(point)
    assert lat == pytest.approx(-6.2088)
    assert lng == pytest.approx(106.8456)
    assert extract_lat_lng(None) == (None, None)


def test_api_validation_rejects_invalid_inputs() -> None:
    client = TestClient(app)

    # Invalid X-User-Id header (does not require DB)
    resp = client.get("/api/depots", headers={"X-User-Id": "not-a-uuid"})
    assert resp.status_code == 400

    # Override get_current_user for pure request body validation checks
    fake_user = User(id=uuid.uuid4(), email="val@test.local", password_hash="x")
    app.dependency_overrides[get_current_user] = lambda: fake_user
    try:
        # Depot: empty name / mismatched coordinates
        resp = client.post(
            "/api/depots", json={"name": "   ", "address": "Jl. Sudirman"}
        )
        assert resp.status_code == 422

        resp = client.post(
            "/api/depots",
            json={"name": "Hub", "address": "Jl. Sudirman", "latitude": -6.2},
        )
        assert resp.status_code == 422

        # Manifest: invalid status
        resp = client.post(
            "/api/manifests",
            json={"manifest_date": "2026-11-27", "status": "unknown"},
        )
        assert resp.status_code == 422

        # Package: empty recipient_name and invalid source
        resp = client.post(
            f"/api/manifests/{uuid.uuid4()}/packages",
            json={
                "recipient_name": "  ",
                "address_text": "Jl. Thamrin 1",
                "source": "api",
            },
        )
        assert resp.status_code == 422
    finally:
        app.dependency_overrides.clear()


@requires_postgres
def test_crud_relationships_ownership_and_persistence() -> None:
    client = TestClient(app)
    db = SessionLocal()

    user_a = User(email=f"a-{uuid.uuid4()}@test.local", password_hash="hash-a")
    user_b = User(email=f"b-{uuid.uuid4()}@test.local", password_hash="hash-b")
    db.add_all([user_a, user_b])
    db.commit()
    db.refresh(user_a)
    db.refresh(user_b)

    headers_a = {"X-User-Id": str(user_a.id)}
    headers_b = {"X-User-Id": str(user_b.id)}

    try:
        # 1. Depot CRUD
        depot_resp = client.post(
            "/api/depots",
            headers=headers_a,
            json={
                "name": "Hub Jakarta",
                "address": "Jl. Sudirman No. 1",
                "latitude": -6.2088,
                "longitude": 106.8456,
            },
        )
        assert depot_resp.status_code == 201
        depot = depot_resp.json()
        assert depot["latitude"] == pytest.approx(-6.2088)
        assert depot["longitude"] == pytest.approx(106.8456)

        # Ownership check: User B cannot read User A's depot
        assert client.get(f"/api/depots/{depot['id']}", headers=headers_b).status_code == 404

        # Update depot
        upd_depot = client.put(
            f"/api/depots/{depot['id']}",
            headers=headers_a,
            json={"name": "Hub Jakarta Pusat"},
        )
        assert upd_depot.status_code == 200
        assert upd_depot.json()["name"] == "Hub Jakarta Pusat"

        # 2. Manifest CRUD
        manifest_resp = client.post(
            "/api/manifests",
            headers=headers_a,
            json={
                "depot_id": depot["id"],
                "manifest_date": date(2026, 11, 27).isoformat(),
                "return_to_depot": True,
            },
        )
        assert manifest_resp.status_code == 201
        manifest = manifest_resp.json()
        assert manifest["status"] == "draft"

        # Ownership check: User B cannot read User A's manifest
        assert (
            client.get(f"/api/manifests/{manifest['id']}", headers=headers_b).status_code
            == 404
        )

        # 3. Package CRUD + duplicate tracking number check
        pkg1_resp = client.post(
            f"/api/manifests/{manifest['id']}/packages",
            headers=headers_a,
            json={
                "recipient_name": "Budi",
                "tracking_number": "RESI-001",
                "address_text": "Jl. Merdeka 10",
            },
        )
        assert pkg1_resp.status_code == 201
        pkg1 = pkg1_resp.json()

        dup_resp = client.post(
            f"/api/manifests/{manifest['id']}/packages",
            headers=headers_a,
            json={
                "recipient_name": "Siti",
                "tracking_number": "RESI-001",
                "address_text": "Jl. Merdeka 10",
            },
        )
        assert dup_resp.status_code == 409

        # Multiple packages can share one DeliveryStop
        stop = DeliveryStop(
            manifest_id=uuid.UUID(manifest["id"]),
            address_key="jl-merdeka-10",
            address_text="Jl. Merdeka 10",
        )
        db.add(stop)
        db.commit()
        db.refresh(stop)

        pkg2 = Package(
            manifest_id=uuid.UUID(manifest["id"]),
            delivery_stop_id=stop.id,
            recipient_name="Ani",
            address_text="Jl. Merdeka 10",
            source="manual",
        )
        db.execute(
            text("UPDATE packages SET delivery_stop_id = :stop_id WHERE id = :pkg_id"),
            {"stop_id": stop.id, "pkg_id": uuid.UUID(pkg1["id"])},
        )
        db.add(pkg2)
        db.commit()
        db.refresh(stop)
        assert len(stop.packages) == 2

        # Delete package, manifest, depot
        assert client.delete(f"/api/packages/{pkg1['id']}", headers=headers_a).status_code == 204
        assert client.delete(f"/api/manifests/{manifest['id']}", headers=headers_a).status_code == 204
        assert client.delete(f"/api/depots/{depot['id']}", headers=headers_a).status_code == 204
    finally:
        db.delete(user_a)
        db.delete(user_b)
        db.commit()
        db.close()
