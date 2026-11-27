import uuid
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.api.stops import get_geocoding_adapter
from app.core.database import SessionLocal, check_database_health
from app.main import app
from app.models import User
from app.services.geocoding import (
    GeocodingConfigurationError,
    GeocodingResult,
    GoogleGeocodingAdapter,
)
from app.services.stops import normalize_address_key


def _pg_available() -> bool:
    db_status, postgis_status = check_database_health()
    return db_status == "connected" and postgis_status == "available"


requires_postgres = pytest.mark.skipif(
    not _pg_available(),
    reason="PostgreSQL + PostGIS is not running locally (start via `docker compose up -d db`).",
)


def _mock_client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_google_geocoding_requires_api_key() -> None:
    adapter = GoogleGeocodingAdapter(api_key="")
    with pytest.raises(GeocodingConfigurationError):
        adapter.geocode("Jl. Sudirman No. 1, Jakarta")


def test_google_geocoding_valid_single_result() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "status": "OK",
                "results": [
                    {
                        "formatted_address": "Jl. Jend. Sudirman No.1, Jakarta",
                        "place_id": "abc",
                        "geometry": {
                            "location": {"lat": -6.2088, "lng": 106.8456},
                            "location_type": "ROOFTOP",
                        },
                    }
                ],
            },
        )

    adapter = GoogleGeocodingAdapter(api_key="test-key", client=_mock_client(handler))
    res = adapter.geocode("Jl. Sudirman 1")
    assert res.status == "valid"
    assert res.normalized_address == "Jl. Jend. Sudirman No.1, Jakarta"
    assert res.latitude == pytest.approx(-6.2088)
    assert res.longitude == pytest.approx(106.8456)


def test_google_geocoding_ambiguous_on_multiple_or_partial() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "status": "OK",
                "results": [
                    {
                        "formatted_address": "Jl. Merdeka, Jakarta",
                        "partial_match": True,
                        "geometry": {"location": {"lat": -6.17, "lng": 106.82}},
                    }
                ],
            },
        )

    adapter = GoogleGeocodingAdapter(api_key="test-key", client=_mock_client(handler))
    res = adapter.geocode("Jl. Merdeka")
    assert res.status == "ambiguous"
    assert res.latitude is None
    assert len(res.candidates) == 1


def test_google_geocoding_handles_zero_results_quota_and_timeout() -> None:
    zero_client = _mock_client(
        lambda _r: httpx.Response(200, json={"status": "ZERO_RESULTS", "results": []})
    )
    assert (
        GoogleGeocodingAdapter(api_key="k", client=zero_client).geocode("???").status
        == "not_found"
    )

    quota_client = _mock_client(
        lambda _r: httpx.Response(
            200, json={"status": "OVER_QUERY_LIMIT", "error_message": "Quota exceeded"}
        )
    )
    assert (
        GoogleGeocodingAdapter(api_key="k", client=quota_client).geocode("x").status
        == "quota_exceeded"
    )

    def timeout_handler(_r: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    timeout_client = _mock_client(timeout_handler)
    assert (
        GoogleGeocodingAdapter(api_key="k", client=timeout_client).geocode("x").status
        == "timeout"
    )


def test_normalize_address_key() -> None:
    assert (
        normalize_address_key("  Jl.  Sudirman   No. 1 \n Jakarta ")
        == "jl. sudirman no. 1 jakarta"
    )


def test_confirm_location_validation() -> None:
    client = TestClient(app)
    fake_user = User(id=uuid.uuid4(), email="val@test.local", password_hash="x")
    app.dependency_overrides[get_current_user] = lambda: fake_user
    try:
        resp = client.post(
            f"/api/packages/{uuid.uuid4()}/confirm-location",
            json={"normalized_address": "  ", "latitude": -6.2, "longitude": 106.8},
        )
        assert resp.status_code == 422

        resp = client.post(
            f"/api/packages/{uuid.uuid4()}/confirm-location",
            json={
                "normalized_address": "Jl. Sudirman 1",
                "latitude": 120.0,
                "longitude": 106.8,
            },
        )
        assert resp.status_code == 422
    finally:
        app.dependency_overrides.clear()


@requires_postgres
def test_validate_addresses_and_stop_grouping_integration() -> None:
    class StubGeocoder:
        def geocode(self, address: str) -> GeocodingResult:
            if "Sudirman" in address:
                return GeocodingResult(
                    status="valid",
                    provider="stub",
                    normalized_address="Jl. Jend. Sudirman No. 1, Jakarta",
                    latitude=-6.2088,
                    longitude=106.8456,
                )
            return GeocodingResult(
                status="not_found",
                provider="stub",
                error_message="Not found",
            )

    client = TestClient(app)
    db = SessionLocal()
    user = User(email=f"m2-{uuid.uuid4()}@test.local", password_hash="hash")
    db.add(user)
    db.commit()
    db.refresh(user)
    headers = {"X-User-Id": str(user.id)}

    app.dependency_overrides[get_geocoding_adapter] = lambda: StubGeocoder()
    try:
        manifest = client.post(
            "/api/manifests",
            headers=headers,
            json={"manifest_date": date(2026, 11, 27).isoformat()},
        ).json()

        p1 = client.post(
            f"/api/manifests/{manifest['id']}/packages",
            headers=headers,
            json={"recipient_name": "Budi", "address_text": "Jl. Sudirman 1"},
        ).json()
        p2 = client.post(
            f"/api/manifests/{manifest['id']}/packages",
            headers=headers,
            json={"recipient_name": "Siti", "address_text": "Jl. Sudirman No. 1"},
        ).json()
        p3 = client.post(
            f"/api/manifests/{manifest['id']}/packages",
            headers=headers,
            json={"recipient_name": "Unknown", "address_text": "Alamat Tidak Jelas"},
        ).json()

        val_resp = client.post(
            f"/api/manifests/{manifest['id']}/validate-addresses",
            headers=headers,
            json={},
        )
        assert val_resp.status_code == 200
        data = val_resp.json()
        assert len(data["stops"]) == 1
        assert data["stops"][0]["package_count"] == 2

        # Package 3 had no coordinates so it must remain ungrouped
        p3_after = client.get(f"/api/packages/{p3['id']}", headers=headers).json()
        assert p3_after["delivery_stop_id"] is None
        assert p3_after["latitude"] is None

        # Confirming location for Package 3 creates a second stop
        conf = client.post(
            f"/api/packages/{p3['id']}/confirm-location",
            headers=headers,
            json={
                "normalized_address": "Jl. Thamrin No. 5, Jakarta",
                "latitude": -6.193,
                "longitude": 106.823,
            },
        )
        assert conf.status_code == 200
        assert conf.json()["delivery_stop_id"] is not None

        stops = client.get(
            f"/api/manifests/{manifest['id']}/stops", headers=headers
        ).json()
        assert len(stops) == 2
        assert {p1["id"], p2["id"]}
    finally:
        app.dependency_overrides.clear()
        db.delete(user)
        db.commit()
        db.close()
