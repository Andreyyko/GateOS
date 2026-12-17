"""Gate command orchestration — backend is source of truth.

Flow: validate → persist PENDING → MQTT publish → device ACK/telemetry updates status.
ACK ≠ COMPLETED.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import bad_request, conflict, forbidden, not_found
from app.models.command import Command, DeviceEvent
from app.models.device import Device
from app.models.enums import (
    CommandAction,
    CommandStatus,
    ConnectionStatus,
    GateState,
    UserRole,
)
from app.models.gate import Gate, GateDevice
from app.models.user import User
from app.mqtt.bridge import get_mqtt_bridge
from app.schemas.command import CommandOut, DeviceEventOut, GateCommandRequest
from app.schemas.common import Page, page_meta
from app.services.audit import write_audit
from app.services.device_service import HEARTBEAT_STALE_AFTER, effective_ui_state
from app.services.gate_service import get_gate_for_org
from gateos_protocol.enums import CommandAction as ProtoAction
from gateos_protocol.enums import GateState as ProtoGate
from gateos_protocol.messages import CommandMessage
from gateos_protocol.state_machine import can_accept_command

logger = logging.getLogger("gateos.commands")

IN_FLIGHT = {
    CommandStatus.PENDING,
    CommandStatus.ACCEPTED,
    CommandStatus.EXECUTING,
}

MOVEMENT_ACTIONS = {CommandAction.OPEN, CommandAction.CLOSE}


def _as_gate_state(value: GateState | str) -> GateState:
    return value if isinstance(value, GateState) else GateState(value)


def _as_action(value: CommandAction | str) -> CommandAction:
    return value if isinstance(value, CommandAction) else CommandAction(value)


def _proto_state(state: GateState) -> ProtoGate:
    return ProtoGate(state.value)


def _proto_action(action: CommandAction) -> ProtoAction:
    return ProtoAction(action.value)


def _command_out(cmd: Command) -> CommandOut:
    return CommandOut.model_validate(cmd)


async def _primary_device_for_gate(db: AsyncSession, gate: Gate) -> Device:
    if not gate.device_links:
        raise bad_request("Gate has no linked device")
    primary = next((link for link in gate.device_links if link.is_primary), None)
    link = primary or gate.device_links[0]
    device = await db.get(Device, link.device_id)
    if device is None:
        raise not_found("Device")
    return device


async def _active_inflight(
    db: AsyncSession,
    *,
    device_id: UUID,
    exclude_command_id: UUID | None = None,
) -> Command | None:
    query = select(Command).where(
        Command.device_id == device_id,
        Command.status.in_(list(IN_FLIGHT)),
    )
    if exclude_command_id is not None:
        query = query.where(Command.id != exclude_command_id)
    query = query.order_by(Command.issued_at.desc())
    result = await db.execute(query)
    return result.scalars().first()


def _device_is_reachable(device: Device) -> bool:
    if device.connection_status != ConnectionStatus.ONLINE:
        return False
    if device.last_heartbeat_at is None:
        return False
    hb = device.last_heartbeat_at
    if hb.tzinfo is None:
        hb = hb.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - hb <= HEARTBEAT_STALE_AFTER


async def issue_gate_command(
    db: AsyncSession,
    *,
    org_id: UUID,
    gate_id: UUID,
    actor: User | None,
    actor_role: UserRole,
    payload: GateCommandRequest,
    source: str = "user",
) -> CommandOut:
    action = _as_action(payload.action)

    # Privilege: fault injection is admin+ (system automations never inject faults)
    if action == CommandAction.INJECT_FAULT:
        if source != "user" or actor is None or actor_role == UserRole.GUEST:
            raise forbidden("INJECT_FAULT requires ADMIN or OWNER")

    # Automations may only issue safe allowlisted movement/stop actions
    if source == "automation" and action not in {
        CommandAction.OPEN,
        CommandAction.CLOSE,
        CommandAction.STOP,
    }:
        raise forbidden(f"Automation cannot issue {action.value}")

    gate = await get_gate_for_org(db, org_id, gate_id)
    if not gate.is_active:
        raise bad_request("Gate is inactive")

    device = await _primary_device_for_gate(db, gate)

    # Idempotent retry with same command_id
    if payload.command_id is not None:
        existing = await db.get(Command, payload.command_id)
        if existing is not None:
            if existing.organization_id != org_id or existing.gate_id != gate_id:
                raise conflict("command_id belongs to a different gate/org")
            return _command_out(existing)

    # Offline / unknown: never send movement; STOP may still be attempted
    ui_state = effective_ui_state(device)
    if action in MOVEMENT_ACTIONS:
        if not _device_is_reachable(device):
            raise conflict("Device offline or heartbeat stale; cannot issue movement command")
        if ui_state == GateState.UNKNOWN:
            raise conflict("Device state is UNKNOWN; cannot issue movement command")

    # Validate against reported state machine (source of truth for authorization)
    reported = _as_gate_state(device.reported_state)
    check_state = reported if _device_is_reachable(device) else GateState.UNKNOWN
    if not can_accept_command(_proto_state(check_state), _proto_action(action)):
        raise conflict(
            f"Action {action.value} not allowed in gate state {check_state.value}"
        )

    # Conflict: reject simultaneous OPEN/CLOSE while another movement is in flight.
    # STOP always preempts and is allowed.
    inflight = await _active_inflight(db, device_id=device.id)
    if inflight is not None and action in MOVEMENT_ACTIONS:
        inflight_action = _as_action(inflight.action)
        inflight_status = (
            inflight.status
            if isinstance(inflight.status, CommandStatus)
            else CommandStatus(inflight.status)
        )
        raise conflict(
            f"Conflicting command already in flight "
            f"({inflight_action.value} status={inflight_status.value})"
        )

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=payload.expires_in)
    command_id = payload.command_id or uuid4()
    params = dict(payload.params or {})
    if source != "user":
        params.setdefault("source", source)

    command = Command(
        id=command_id,
        organization_id=org_id,
        gate_id=gate.id,
        device_id=device.id,
        issued_by_user_id=actor.id if actor is not None else None,
        action=action,
        status=CommandStatus.PENDING,
        issued_at=now,
        expires_at=expires_at,
        params=params,
        gate_state_at_issue=check_state,
        message=f"source={source}" if source != "user" else None,
    )
    db.add(command)
    await write_audit(
        db,
        action="command.issued",
        actor_user_id=actor.id if actor is not None else None,
        organization_id=org_id,
        resource_type="command",
        resource_id=str(command.id),
        message=f"Issued {action.value} ({source})",
        metadata={
            "gate_id": str(gate.id),
            "device_id": str(device.id),
            "source": source,
        },
    )
    await db.commit()
    await db.refresh(command)

    # Publish over MQTT (never retained)
    mqtt_payload = CommandMessage(
        command_id=command.id,
        action=_proto_action(action),
        issued_at=now,
        expires_in=payload.expires_in,
        params=payload.params or {},
    ).model_dump(mode="json")

    try:
        bridge = get_mqtt_bridge()
        if not bridge.is_connected:
            command.status = CommandStatus.FAILED
            command.message = "MQTT bridge not connected"
            command.completed_at = datetime.now(timezone.utc)
            await db.commit()
            await db.refresh(command)
            await _broadcast_command(command)
            return _command_out(command)
        bridge.publish_command(device.external_id, mqtt_payload)
    except Exception as exc:
        logger.exception("Failed to publish command %s", command.id)
        command.status = CommandStatus.FAILED
        command.message = f"MQTT publish failed: {exc}"
        command.completed_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(command)

    await _broadcast_command(command)
    return _command_out(command)


async def _broadcast_command(command: Command) -> None:
    from app.websockets.broadcast import command_payload, publish

    await publish(command.organization_id, "command.updated", command_payload(command))


async def inject_fault(
    db: AsyncSession,
    *,
    org_id: UUID,
    gate_id: UUID,
    actor: User,
    actor_role: UserRole,
    fault: str,
    expires_in: int = 10,
) -> CommandOut:
    return await issue_gate_command(
        db,
        org_id=org_id,
        gate_id=gate_id,
        actor=actor,
        actor_role=actor_role,
        payload=GateCommandRequest(
            action=CommandAction.INJECT_FAULT,
            expires_in=expires_in,
            params={"fault": fault.upper()},
        ),
    )


async def get_command(
    db: AsyncSession,
    *,
    org_id: UUID,
    command_id: UUID,
) -> CommandOut:
    result = await db.execute(
        select(Command).where(Command.id == command_id, Command.organization_id == org_id)
    )
    command = result.scalar_one_or_none()
    if command is None:
        raise not_found("Command")
    return _command_out(command)


async def list_commands(
    db: AsyncSession,
    *,
    org_id: UUID,
    gate_id: UUID | None = None,
    device_id: UUID | None = None,
    status: CommandStatus | None = None,
    page: int = 1,
    page_size: int = 20,
) -> Page[CommandOut]:
    query = select(Command).where(Command.organization_id == org_id)
    count_q = select(func.count()).select_from(Command).where(Command.organization_id == org_id)
    if gate_id is not None:
        query = query.where(Command.gate_id == gate_id)
        count_q = count_q.where(Command.gate_id == gate_id)
    if device_id is not None:
        query = query.where(Command.device_id == device_id)
        count_q = count_q.where(Command.device_id == device_id)
    if status is not None:
        query = query.where(Command.status == status)
        count_q = count_q.where(Command.status == status)

    total = (await db.execute(count_q)).scalar_one()
    result = await db.execute(
        query.order_by(Command.issued_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [_command_out(c) for c in result.scalars().all()]
    return Page(items=items, meta=page_meta(total, page, page_size))


async def list_events(
    db: AsyncSession,
    *,
    org_id: UUID,
    gate_id: UUID | None = None,
    device_id: UUID | None = None,
    event_type: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> Page[DeviceEventOut]:
    query = select(DeviceEvent).where(DeviceEvent.organization_id == org_id)
    count_q = (
        select(func.count()).select_from(DeviceEvent).where(DeviceEvent.organization_id == org_id)
    )
    if gate_id is not None:
        query = query.where(DeviceEvent.gate_id == gate_id)
        count_q = count_q.where(DeviceEvent.gate_id == gate_id)
    if device_id is not None:
        query = query.where(DeviceEvent.device_id == device_id)
        count_q = count_q.where(DeviceEvent.device_id == device_id)
    if event_type is not None:
        query = query.where(DeviceEvent.event_type == event_type)
        count_q = count_q.where(DeviceEvent.event_type == event_type)

    total = (await db.execute(count_q)).scalar_one()
    result = await db.execute(
        query.order_by(DeviceEvent.occurred_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [DeviceEventOut.model_validate(e) for e in result.scalars().all()]
    return Page(items=items, meta=page_meta(total, page, page_size))


async def expire_stale_commands(db: AsyncSession) -> int:
    """Mark PENDING commands past expires_at as EXPIRED."""
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(Command).where(
            Command.status == CommandStatus.PENDING,
            Command.expires_at < now,
        )
    )
    count = 0
    for command in result.scalars().all():
        command.status = CommandStatus.EXPIRED
        command.message = "Expired before device acknowledgement"
        command.completed_at = now
        count += 1
    if count:
        await db.commit()
    return count
