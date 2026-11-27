from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_returns_status(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.main.check_database_health",
        lambda: ("connected", "available"),
    )
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "app": "RuteKurir API",
        "database": "connected",
        "postgis": "available",
    }


def test_api_health_endpoint_handles_unavailable_db(monkeypatch) -> None:
    monkeypatch.setattr(
        "app.main.check_database_health",
        lambda: ("unavailable", "unavailable"),
    )
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["database"] == "unavailable"
    assert response.json()["postgis"] == "unavailable"
