"""Persist inbound MQTT device messages into PostgreSQL."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.command import Command, DeviceEvent
from app.models.device import Device, Sensor
from app.models.enums import CommandStatus, ConnectionStatus, GateState, Severity
from app.models.gate import Gate
from gateos_protocol.messages import (
    CommandAckMessage,
    DeviceEventMessage,
    DeviceStatusMessage,
    TelemetryMessage,
)
from gateos_protocol.topics import TopicBuilder

logger = logging.getLogger("gateos.mqtt.handlers")

SENSOR_KEYS = [
    ("limit_open", "Limit switch OPEN"),
    ("limit_closed", "Limit switch CLOSED"),
    ("photoelectric", "Photoelectric sensor"),
    ("obstruction", "Obstruction sensor"),
    ("manual_button", "Manual control button"),
    ("power_ok", "Power OK"),
    ("motor_relay", "Motor relay"),
    ("direction_open", "Direction OPEN"),
    ("direction_close", "Direction CLOSE"),
]


def _aware(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


async def get_device_by_external_id(db: AsyncSession, external_id: str) -> Device | None:
    result = await db.execute(
        select(Device)
        .where(Device.external_id == external_id)
        .options(selectinload(Device.gate_links), selectinload(Device.sensors))
    )
    return result.scalar_one_or_none()


async def handle_status(db: AsyncSession, payload: dict[str, Any], device_id: str) -> None:
    try:
        msg = DeviceStatusMessage.model_validate(payload)
    except ValidationError:
        logger.warning("Invalid status payload device_id=%s", device_id)
        return

    device = await get_device_by_external_id(db, msg.device_id or device_id)
    if device is None:
        logger.info("Ignoring status for unknown device %s", msg.device_id)
        return

    now = _aware(msg.timestamp)
    device.connection_status = ConnectionStatus(msg.connection.value)
    device.last_heartbeat_at = now
    device.last_communication_at = now
    if msg.firmware_version:
        device.firmware_version = msg.firmware_version
    if msg.hardware_model:
        device.hardware_model = msg.hardware_model
    if msg.ip_address:
        device.ip_address = msg.ip_address
    device.last_error = msg.last_error
    if msg.capabilities:
        device.capabilities = list(msg.capabilities)

    if msg.connection == ConnectionStatus.OFFLINE:
        # Do not invent gate state while offline
        await _record_event(
            db,
            device,
            event_type="DEVICE_OFFLINE",
            severity=Severity.WARNING,
            message="Device reported offline (status/LWT)",
            occurred_at=now,
        )

    from app.websockets.broadcast import device_payload, publish

    await publish(device.organization_id, "device.updated", device_payload(device))

    if getattr(msg.connection, "value", str(msg.connection)) == "OFFLINE":
        try:
            from app.services.automation_engine import on_device_status

            await on_device_status(
                db,
                org_id=device.organization_id,
                device_id=device.id,
                connection="OFFLINE",
            )
        except Exception:
            logger.exception("Automation hook on device status failed")


async def handle_lwt(db: AsyncSession, payload: dict[str, Any], device_id: str) -> None:
    # LWT often mirrors status OFFLINE
    if "connection" not in payload:
        payload = {**payload, "connection": "OFFLINE", "device_id": device_id}
    await handle_status(db, payload, device_id)


async def handle_telemetry(db: AsyncSession, payload: dict[str, Any], device_id: str) -> None:
    try:
        msg = TelemetryMessage.model_validate(payload)
    except ValidationError:
        logger.warning("Invalid telemetry payload device_id=%s", device_id)
        return

    device = await get_device_by_external_id(db, msg.device_id or device_id)
    if device is None:
        logger.info("Ignoring telemetry for unknown device %s", msg.device_id)
        return

    now = _aware(msg.timestamp)
    device.last_communication_at = now
    device.reported_state = GateState(msg.gate_state.value)
    device.last_telemetry = msg.model_dump(mode="json")
    if msg.firmware_version:
        device.firmware_version = msg.firmware_version

    # Propagate to linked gates
    updated_gates: list[Gate] = []
    for link in device.gate_links:
        gate = await db.get(Gate, link.gate_id)
        if gate is None:
            continue
        gate.reported_state = GateState(msg.gate_state.value)
        gate.position_pct = msg.position_pct
        updated_gates.append(gate)

    await _upsert_sensors(db, device, msg)

    from app.websockets.broadcast import device_payload, gate_payload, publish

    await publish(device.organization_id, "device.updated", device_payload(device))
    await publish(
        device.organization_id,
        "telemetry",
        {
            "device_id": str(device.id),
            "external_id": device.external_id,
            "telemetry": device.last_telemetry,
        },
    )
    for gate in updated_gates:
        await publish(device.organization_id, "gate.updated", gate_payload(gate))

    try:
        from app.services.automation_engine import note_gate_state, on_telemetry

        for gate in updated_gates:
            note_gate_state(gate.id, gate.reported_state)
        await on_telemetry(
            db,
            org_id=device.organization_id,
            device_id=device.id,
            gate_ids=[g.id for g in updated_gates],
        )
    except Exception:
        logger.exception("Automation hook on telemetry failed")


async def handle_event(db: AsyncSession, payload: dict[str, Any], device_id: str) -> None:
    try:
        msg = DeviceEventMessage.model_validate(payload)
    except ValidationError:
        logger.warning("Invalid event payload device_id=%s", device_id)
        return

    device = await get_device_by_external_id(db, msg.device_id or device_id)
    if device is None:
        logger.info("Ignoring event for unknown device %s", msg.device_id)
        return

    device.last_communication_at = _aware(msg.timestamp)
    await _record_event(
        db,
        device,
        event_type=msg.event_type,
        severity=Severity(msg.severity.value),
        message=msg.message,
        occurred_at=_aware(msg.timestamp),
        gate_state=GateState(msg.gate_state.value) if msg.gate_state else None,
        payload=msg.payload,
        command_id=msg.command_id,
        event_id=msg.event_id,
    )
    from app.websockets.broadcast import publish

    await publish(
        device.organization_id,
        "event.created",
        {
            "device_id": str(device.id),
            "external_id": device.external_id,
            "event_type": msg.event_type,
            "severity": msg.severity.value,
            "message": msg.message,
            "gate_state": msg.gate_state.value if msg.gate_state else None,
            "occurred_at": _aware(msg.timestamp).isoformat(),
        },
    )


_ACK_RANK = {
    CommandStatus.PENDING: 0,
    CommandStatus.ACCEPTED: 1,
    CommandStatus.EXECUTING: 2,
    CommandStatus.COMPLETED: 3,
    CommandStatus.FAILED: 3,
    CommandStatus.EXPIRED: 3,
}


async def handle_ack(db: AsyncSession, payload: dict[str, Any], device_id: str) -> None:
    try:
        msg = CommandAckMessage.model_validate(payload)
    except ValidationError:
        logger.warning("Invalid ack payload device_id=%s", device_id)
        return

    result = await db.execute(select(Command).where(Command.id == msg.command_id))
    command = result.scalar_one_or_none()
    if command is None:
        logger.info("Ack for unknown command_id=%s", msg.command_id)
        return

    new_status = CommandStatus(msg.status.value)
    current = (
        command.status
        if isinstance(command.status, CommandStatus)
        else CommandStatus(command.status)
    )
    # Do not regress terminal or higher-rank statuses (duplicate/out-of-order acks)
    if _ACK_RANK.get(new_status, 0) < _ACK_RANK.get(current, 0):
        logger.debug(
            "Ignoring regressive ack %s -> %s for %s",
            current,
            new_status,
            msg.command_id,
        )
        return
    if current in {
        CommandStatus.COMPLETED,
        CommandStatus.FAILED,
        CommandStatus.EXPIRED,
    } and new_status != current:
        return

    command.status = new_status
    if msg.message is not None:
        command.message = msg.message
    now = _aware(msg.timestamp)
    if new_status in {CommandStatus.ACCEPTED, CommandStatus.EXECUTING} and command.accepted_at is None:
        command.accepted_at = now
    if new_status in {
        CommandStatus.COMPLETED,
        CommandStatus.FAILED,
        CommandStatus.EXPIRED,
    }:
        command.completed_at = now

    device = await get_device_by_external_id(db, msg.device_id or device_id)
    if device is not None:
        device.last_communication_at = now
        if msg.gate_state is not None:
            device.reported_state = GateState(msg.gate_state.value)
            # Propagate to linked gates
            for link in device.gate_links:
                gate = await db.get(Gate, link.gate_id)
                if gate is not None:
                    gate.reported_state = GateState(msg.gate_state.value)

    from app.websockets.broadcast import command_payload, publish

    await publish(command.organization_id, "command.updated", command_payload(command))


async def dispatch_message(
    db: AsyncSession,
    topics: TopicBuilder,
    topic: str,
    payload: dict[str, Any],
) -> None:
    device_id = topics.parse_device_id(topic)
    if not device_id:
        return
    leaf = topic.rsplit("/", 1)[-1]
    if leaf == "status":
        await handle_status(db, payload, device_id)
    elif leaf == "lwt":
        await handle_lwt(db, payload, device_id)
    elif leaf == "telemetry":
        await handle_telemetry(db, payload, device_id)
    elif leaf == "events":
        await handle_event(db, payload, device_id)
    elif leaf == "ack":
        await handle_ack(db, payload, device_id)
    else:
        logger.debug("Unhandled topic leaf=%s", leaf)


async def _upsert_sensors(db: AsyncSession, device: Device, msg: TelemetryMessage) -> None:
    sensors_by_key = {s.sensor_key: s for s in device.sensors}
    primary_gate_id = next((link.gate_id for link in device.gate_links if link.is_primary), None)
    if primary_gate_id is None and device.gate_links:
        primary_gate_id = device.gate_links[0].gate_id

    signals = msg.sensors.model_dump()
    for key, label in SENSOR_KEYS:
        value = bool(signals.get(key, False))
        sensor = sensors_by_key.get(key)
        if sensor is None:
            sensor = Sensor(
                device_id=device.id,
                gate_id=primary_gate_id,
                name=label,
                sensor_key=key,
                gpio_label=key.upper(),
                value_bool=value,
                is_faulty=False,
            )
            db.add(sensor)
        else:
            sensor.value_bool = value
            if sensor.gate_id is None and primary_gate_id is not None:
                sensor.gate_id = primary_gate_id


async def _record_event(
    db: AsyncSession,
    device: Device,
    *,
    event_type: str,
    severity: Severity,
    message: str | None,
    occurred_at: datetime,
    gate_state: GateState | None = None,
    payload: dict[str, Any] | None = None,
    command_id: UUID | None = None,
    event_id: UUID | None = None,
) -> None:
    primary_gate_id = next((link.gate_id for link in device.gate_links if link.is_primary), None)
    if primary_gate_id is None and device.gate_links:
        primary_gate_id = device.gate_links[0].gate_id

    kwargs: dict[str, Any] = {
        "organization_id": device.organization_id,
        "device_id": device.id,
        "gate_id": primary_gate_id,
        "command_id": command_id,
        "event_type": event_type,
        "severity": severity,
        "message": message,
        "gate_state": gate_state,
        "payload": payload or {},
        "occurred_at": occurred_at,
    }
    if event_id is not None:
        kwargs["id"] = event_id
    db.add(DeviceEvent(**kwargs))
