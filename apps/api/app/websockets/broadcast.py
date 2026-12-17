"""Helpers to publish domain updates onto the WebSocket hub."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from app.models.command import Command, DeviceEvent
from app.models.device import Device
from app.models.gate import Gate
from app.websockets.hub import get_ws_hub

logger = logging.getLogger("gateos.ws.broadcast")


def _enum(value: Any) -> Any:
    return value.value if hasattr(value, "value") else value


def device_payload(device: Device) -> dict[str, Any]:
    return {
        "id": str(device.id),
        "organization_id": str(device.organization_id),
        "external_id": device.external_id,
        "name": device.name,
        "connection_status": _enum(device.connection_status),
        "reported_state": _enum(device.reported_state),
        "last_heartbeat_at": device.last_heartbeat_at.isoformat()
        if device.last_heartbeat_at
        else None,
        "last_communication_at": device.last_communication_at.isoformat()
        if device.last_communication_at
        else None,
        "last_error": device.last_error,
        "last_telemetry": device.last_telemetry,
        "firmware_version": device.firmware_version,
        "hardware_model": device.hardware_model,
    }


def gate_payload(gate: Gate) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": str(gate.id),
        "site_id": str(gate.site_id),
        "name": gate.name,
        "reported_state": _enum(gate.reported_state),
        "position_pct": gate.position_pct,
        "is_active": gate.is_active,
    }
    # Only include when relationship is loaded — avoid wiping UI state with null
    links = getattr(gate, "__dict__", {}).get("device_links")
    if links is not None:
        primary = next((str(link.device_id) for link in links if link.is_primary), None)
        if primary is None and links:
            primary = str(links[0].device_id)
        payload["primary_device_id"] = primary
    return payload


def command_payload(command: Command) -> dict[str, Any]:
    return {
        "id": str(command.id),
        "organization_id": str(command.organization_id),
        "gate_id": str(command.gate_id) if command.gate_id else None,
        "device_id": str(command.device_id),
        "action": _enum(command.action),
        "status": _enum(command.status),
        "message": command.message,
        "issued_at": command.issued_at.isoformat() if command.issued_at else None,
        "completed_at": command.completed_at.isoformat() if command.completed_at else None,
    }


def event_payload(event: DeviceEvent) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "organization_id": str(event.organization_id),
        "device_id": str(event.device_id) if event.device_id else None,
        "gate_id": str(event.gate_id) if event.gate_id else None,
        "event_type": event.event_type,
        "severity": _enum(event.severity),
        "message": event.message,
        "gate_state": _enum(event.gate_state) if event.gate_state else None,
        "occurred_at": event.occurred_at.isoformat() if event.occurred_at else None,
    }


async def publish(org_id: UUID, event: str, data: dict[str, Any]) -> None:
    try:
        await get_ws_hub().broadcast(org_id, event, data)
    except Exception:
        logger.exception("Failed WS broadcast event=%s org=%s", event, org_id)
