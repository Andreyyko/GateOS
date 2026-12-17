"""MQTT TLS configuration wiring (unit, no broker)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from app.core.config import Settings
from app.mqtt.client import MqttClient


def test_mqtt_client_enables_tls_when_configured() -> None:
    settings = Settings(
        secret_key="test-secret-key-phase9-audit",
        mqtt_tls=True,
        mqtt_tls_ca_certs="/tmp/ca.pem",
        mqtt_tls_insecure=False,
        mqtt_enabled=True,
    )
    with patch("app.mqtt.client.mqtt.Client") as client_cls:
        mock_client = MagicMock()
        client_cls.return_value = mock_client
        _ = MqttClient(settings, on_message=lambda _t, _p: None)
        mock_client.tls_set.assert_called_once()
        mock_client.tls_insecure_set.assert_not_called()


def test_mqtt_client_skips_tls_by_default() -> None:
    settings = Settings(
        secret_key="test-secret-key-phase9-audit",
        mqtt_tls=False,
    )
    with patch("app.mqtt.client.mqtt.Client") as client_cls:
        mock_client = MagicMock()
        client_cls.return_value = mock_client
        _ = MqttClient(settings, on_message=lambda _t, _p: None)
        mock_client.tls_set.assert_not_called()
