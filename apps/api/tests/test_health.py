"""Phase 1 health endpoint smoke tests."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_returns_ok() -> None:
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "gateos-api"
    assert data["phase"] == 8


def test_ready_reports_db_and_mqtt_disabled_in_tests() -> None:
    client = TestClient(create_app())
    response = client.get("/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["checks"]["config"] is True
    assert data["checks"]["mqtt"] == "disabled"
