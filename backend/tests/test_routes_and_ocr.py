from datetime import UTC, datetime
import uuid

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_user
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.main import app
from app.models import Base, User
from app.services.ocr import (
    OcrConfigurationError,
    GoogleVisionOcrAdapter,
    parse_receipt_text,
)
from app.services.optimizer import solve_tsp_with_ortools
from app.services.routing import (
    GoogleRoutesMatrixAdapter,
    RoutingConfigurationError,
    RoutingProviderError,
    Waypoint,
)


def test_all_mvp_tables_in_metadata() -> None:
    expected = {
        "users",
        "depots",
        "manifests",
        "delivery_stops",
        "packages",
        "route_versions",
        "route_stops",
        "ocr_jobs",
    }
    assert expected.issubset(set(Base.metadata.tables.keys()))


def test_argon2_and_jwt_roundtrip() -> None:
    hashed = hash_password("super-secret-pass")
    assert verify_password("super-secret-pass", hashed) is True
    assert verify_password("wrong-pass", hashed) is False

    uid = uuid.uuid4()
    token = create_access_token(uid)
    assert decode_access_token(token) == uid


def test_google_routes_matrix_adapter() -> None:
    waypoints = [Waypoint(-6.2, 106.8), Waypoint(-6.21, 106.82)]
    dep = datetime.now(UTC)

    with pytest.raises(RoutingConfigurationError):
        GoogleRoutesMatrixAdapter(api_key="").compute_duration_matrix(waypoints, dep)

    def ok_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=[
                {"originIndex": 0, "destinationIndex": 0, "condition": "ROUTE_EXISTS", "duration": "0s"},
                {"originIndex": 0, "destinationIndex": 1, "condition": "ROUTE_EXISTS", "duration": "420s"},
                {"originIndex": 1, "destinationIndex": 0, "condition": "ROUTE_EXISTS", "duration": "450s"},
                {"originIndex": 1, "destinationIndex": 1, "condition": "ROUTE_EXISTS", "duration": "0s"},
            ],
        )

    adapter = GoogleRoutesMatrixAdapter(
        api_key="key", client=httpx.Client(transport=httpx.MockTransport(ok_handler))
    )
    res = adapter.compute_duration_matrix(waypoints, dep)
    assert res.durations_seconds == [[0, 420], [450, 0]]
    assert res.provider == "google_routes"

    quota_adapter = GoogleRoutesMatrixAdapter(
        api_key="key",
        client=httpx.Client(
            transport=httpx.MockTransport(lambda _r: httpx.Response(429, json={}))
        ),
    )
    with pytest.raises(RoutingProviderError):
        quota_adapter.compute_duration_matrix(waypoints, dep)


def test_ortools_optimizer_open_and_closed_routes() -> None:
    # 0=depot, 1=stop1, 2=stop2. Optimal open path: 0 -> 2 (10s) -> 1 (15s) = 25s
    matrix = [
        [0, 100, 10],
        [100, 0, 15],
        [10, 15, 0],
    ]
    open_plan = solve_tsp_with_ortools(matrix, return_to_depot=False)
    assert open_plan.ordered_stop_indices == [2, 1]
    assert open_plan.total_duration_seconds == 25
    assert open_plan.returns_to_depot is False

    closed_plan = solve_tsp_with_ortools(matrix, return_to_depot=True)
    assert set(closed_plan.ordered_stop_indices) == {1, 2}
    assert closed_plan.total_duration_seconds == 125
    assert closed_plan.returns_to_depot is True


def test_ocr_adapter_and_receipt_parser() -> None:
    with pytest.raises(OcrConfigurationError):
        GoogleVisionOcrAdapter(api_key="").extract_receipt(b"img", "image/jpeg")

    raw = "No. Resi: JNE-12345678\nPenerima: Budi Santoso\nAlamat: Jl. Sudirman No 10\nJakarta Pusat"
    recipient, tracking, address = parse_receipt_text(raw)
    assert tracking == "JNE-12345678"
    assert recipient == "Budi Santoso"
    assert address is not None and "Sudirman" in address


def test_package_status_and_ocr_upload_validation() -> None:
    client = TestClient(app)
    fake_user = User(id=uuid.uuid4(), email="val@test.local", password_hash="x")
    app.dependency_overrides[get_current_user] = lambda: fake_user
    try:
        # Invalid delivery_status on /status
        resp = client.post(
            f"/api/packages/{uuid.uuid4()}/status",
            json={"delivery_status": "pending"},
        )
        assert resp.status_code == 422

        # Register invalid email
        reg = client.post(
            "/api/auth/register",
            json={"email": "bad-email", "password": "password123"},
        )
        assert reg.status_code == 422
    finally:
        app.dependency_overrides.clear()
