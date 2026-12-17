"""Integration: real Mosquitto → API bridge → PostgreSQL.

Requires Compose stack (mosquitto + postgres + migrated/seeded DB).
Skipped automatically when MQTT is unreachable.
"""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone

import paho.mqtt.client as mqtt
import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.db.session import get_session_factory, reset_engine
from app.models.device import Device
from app.models.enums import ConnectionStatus
from app.mqtt.bridge import MqttBridge
from gateos_protocol.messages import DeviceStatusMessage, TelemetryMessage
from gateos_protocol.topics import TopicBuilder


def _mqtt_reachable() -> bool:
    settings = get_settings()
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"probe-{uuid.uuid4().hex[:8]}",
    )
    client.username_pw_set(settings.mqtt_username, settings.mqtt_password)
    try:
        client.connect(settings.mqtt_host, settings.mqtt_port, keepalive=5)
        client.loop_start()
        deadline = time.time() + 3
        while time.time() < deadline:
            if client.is_connected():
                client.loop_stop()
                client.disconnect()
                return True
            time.sleep(0.1)
        client.loop_stop()
        client.disconnect()
        return False
    except Exception:
        return False


@pytest.fixture
def require_mqtt() -> None:
    get_settings.cache_clear()
    if not _mqtt_reachable():
        pytest.skip("MQTT broker not reachable")


@pytest.mark.asyncio
async def test_bridge_persists_heartbeat(require_mqtt: None) -> None:
    reset_engine()
    settings = get_settings()
    # Unique client id so we don't kick the running API bridge
    settings.mqtt_client_id_backend = f"gateos-api-itest-{uuid.uuid4().hex[:8]}"
    bridge = MqttBridge(settings)
    await bridge.start()
    try:
        # Wait for bridge connect
        for _ in range(50):
            if bridge.is_connected:
                break
            time.sleep(0.1)
        assert bridge.is_connected, "API MQTT bridge failed to connect"

        topics = TopicBuilder(settings.mqtt_topic_prefix)
        pub = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=f"itest-pub-{uuid.uuid4().hex[:8]}",
        )
        pub.username_pw_set(settings.mqtt_username, settings.mqtt_password)
        pub.connect(settings.mqtt_host, settings.mqtt_port, keepalive=30)
        pub.loop_start()

        status = DeviceStatusMessage(
            device_id="sim-gate-001",
            connection="ONLINE",  # type: ignore[arg-type]
            firmware_version="itest-1",
            hardware_model="GATEOS-VIRTUAL-S3",
            capabilities=["OPEN"],
            timestamp=datetime.now(timezone.utc),
        )
        pub.publish(
            topics.status("sim-gate-001"),
            status.model_dump_json(),
            qos=1,
            retain=False,
        )

        tel = TelemetryMessage(
            device_id="sim-gate-001",
            gate_state="CLOSED",  # type: ignore[arg-type]
            position_pct=0.0,
            firmware_version="itest-1",
            uptime_sec=1.0,
        )
        pub.publish(topics.telemetry("sim-gate-001"), tel.model_dump_json(), qos=1)

        # Allow async worker to persist
        Session = get_session_factory()
        online = False
        for _ in range(40):
            async with Session() as db:
                result = await db.execute(
                    select(Device).where(Device.external_id == "sim-gate-001")
                )
                device = result.scalar_one_or_none()
                if device and device.connection_status == ConnectionStatus.ONLINE:
                    if device.last_heartbeat_at is not None and device.firmware_version == "itest-1":
                        online = True
                        break
            time.sleep(0.25)

        pub.loop_stop()
        pub.disconnect()
        assert online, "Device heartbeat was not persisted from MQTT"
    finally:
        await bridge.stop()
        reset_engine()
