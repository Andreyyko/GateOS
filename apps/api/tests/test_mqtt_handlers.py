"""Unit tests for MQTT handler persistence (DB required)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.db.session import get_session_factory, reset_engine
from app.models.device import Device
from app.models.enums import ConnectionStatus, GateState
from app.mqtt.handlers import handle_status, handle_telemetry
from gateos_protocol.enums import ConnectionStatus as ProtoConn
from gateos_protocol.enums import GateState as ProtoGate
from gateos_protocol.messages import DeviceStatusMessage, SensorSignals, TelemetryMessage


@pytest.fixture(autouse=True)
def _reset_engine() -> None:
    reset_engine()
    yield
    reset_engine()


@pytest.mark.asyncio
async def test_status_heartbeat_updates_device() -> None:
    Session = get_session_factory()
    async with Session() as db:
        result = await db.execute(select(Device).where(Device.external_id == "sim-gate-001"))
        device = result.scalar_one_or_none()
        if device is None:
            pytest.skip("Seed device sim-gate-001 not present")

        msg = DeviceStatusMessage(
            device_id="sim-gate-001",
            connection=ProtoConn.ONLINE,
            firmware_version="sim-0.3.0-test",
            hardware_model="GATEOS-VIRTUAL-S3",
            capabilities=["OPEN", "CLOSE", "STOP"],
            timestamp=datetime.now(timezone.utc),
        )
        await handle_status(db, msg.model_dump(mode="json"), "sim-gate-001")
        await db.commit()

        await db.refresh(device)
        assert device.connection_status == ConnectionStatus.ONLINE
        assert device.last_heartbeat_at is not None
        assert device.firmware_version == "sim-0.3.0-test"


@pytest.mark.asyncio
async def test_telemetry_updates_reported_state() -> None:
    Session = get_session_factory()
    async with Session() as db:
        result = await db.execute(select(Device).where(Device.external_id == "sim-gate-001"))
        device = result.scalar_one_or_none()
        if device is None:
            pytest.skip("Seed device sim-gate-001 not present")

        msg = TelemetryMessage(
            device_id="sim-gate-001",
            gate_state=ProtoGate.CLOSED,
            position_pct=0.0,
            sensors=SensorSignals(limit_closed=True, power_ok=True),
            firmware_version="sim-0.3.0-test",
            uptime_sec=12.0,
        )
        await handle_telemetry(db, msg.model_dump(mode="json"), "sim-gate-001")
        await db.commit()
        await db.refresh(device)
        assert device.reported_state == GateState.CLOSED
        assert device.last_telemetry is not None
        assert device.last_telemetry["position_pct"] == 0.0
