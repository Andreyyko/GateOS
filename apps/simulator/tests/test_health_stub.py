"""Simulator health API smoke test."""

from gateos_simulator.config import get_settings
from gateos_simulator.device import VirtualDevice
from gateos_simulator.main import create_app
from fastapi.testclient import TestClient


def test_health_with_device() -> None:
    get_settings.cache_clear()
    settings = get_settings()
    # Do not start MQTT in unit test — just construct device object
    device = VirtualDevice(settings)
    client = TestClient(create_app(device))
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["service"] == "gateos-simulator"
    assert data["phase"] == 8
    assert data["mqtt_connected"] is False
