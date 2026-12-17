"""Allowlisted automation evaluator — no arbitrary code execution.

Safety notes for CLOSE:
- Requires fresh ONLINE heartbeat
- Requires telemetry sensors present with power_ok=true and obstruction/photoelectric=false
- Missing/defaulted-but-unverified sensors block auto-close
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.automation import Automation, AutomationExecution
from app.models.command import DeviceEvent
from app.models.device import Device
from app.models.enums import CommandAction, ConnectionStatus, GateState, Severity, UserRole
from app.models.gate import Gate
from app.schemas.command import GateCommandRequest
from app.services import command_service
from app.services.device_service import HEARTBEAT_STALE_AFTER

logger = logging.getLogger("gateos.automations")

# In-memory open timestamps + cooldowns (process-local; fine for single API replica)
_open_since: dict[UUID, datetime] = {}
_last_run: dict[UUID, datetime] = {}
_COOLDOWN = timedelta(seconds=60)
_TELEMETRY_FRESH = timedelta(seconds=15)

# Sensors must be explicitly present in last telemetry for close safety
_REQUIRED_CLOSE_SENSORS = ("power_ok", "obstruction", "photoelectric")


def note_gate_state(gate_id: UUID, state: GateState | str) -> None:
    value = state.value if isinstance(state, GateState) else state
    now = datetime.now(timezone.utc)
    if value == GateState.OPEN.value:
        _open_since.setdefault(gate_id, now)
    else:
        _open_since.pop(gate_id, None)


def _aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _telemetry_fresh(device: Device) -> bool:
    ts = None
    if isinstance(device.last_telemetry, dict):
        raw = device.last_telemetry.get("timestamp")
        if isinstance(raw, str):
            try:
                ts = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            except ValueError:
                ts = None
    ts = _aware(ts) or _aware(device.last_communication_at)
    if ts is None:
        return False
    return datetime.now(timezone.utc) - ts <= _TELEMETRY_FRESH


def _sensors_dict(device: Device) -> dict[str, Any] | None:
    tel = device.last_telemetry
    if not isinstance(tel, dict):
        return None
    sensors = tel.get("sensors")
    return sensors if isinstance(sensors, dict) else None


def sensors_clear_for_close(device: Device) -> tuple[bool, str]:
    """Return (ok, reason). Missing sensors are NOT treated as clear."""
    if device.connection_status != ConnectionStatus.ONLINE:
        return False, "device_offline"
    hb = _aware(device.last_heartbeat_at)
    if hb is None or datetime.now(timezone.utc) - hb > HEARTBEAT_STALE_AFTER:
        return False, "heartbeat_stale"
    if not _telemetry_fresh(device):
        return False, "telemetry_stale"
    sensors = _sensors_dict(device)
    if sensors is None:
        return False, "sensors_missing"
    for key in _REQUIRED_CLOSE_SENSORS:
        if key not in sensors:
            return False, f"sensor_missing:{key}"
    if sensors.get("power_ok") is not True:
        return False, "power_not_ok"
    if sensors.get("obstruction") is True:
        return False, "obstruction"
    if sensors.get("photoelectric") is True:
        return False, "photoelectric"
    # Sensor malfunction flag if present in telemetry extras
    if sensors.get("sensor_malfunction") is True:
        return False, "sensor_malfunction"
    return True, "ok"


async def _load_enabled(db: AsyncSession, org_id: UUID | None = None) -> list[Automation]:
    query = select(Automation).where(Automation.enabled.is_(True))
    if org_id is not None:
        query = query.where(Automation.organization_id == org_id)
    result = await db.execute(query)
    return list(result.scalars().all())


async def _gate_device(db: AsyncSession, gate_id: UUID) -> tuple[Gate | None, Device | None]:
    result = await db.execute(
        select(Gate)
        .where(Gate.id == gate_id)
        .options(selectinload(Gate.device_links))
    )
    gate = result.scalar_one_or_none()
    if gate is None or not gate.device_links:
        return gate, None
    primary = next((l for l in gate.device_links if l.is_primary), gate.device_links[0])
    device = await db.get(Device, primary.device_id)
    return gate, device


def _cooldown_ok(automation_id: UUID) -> bool:
    last = _last_run.get(automation_id)
    if last is None:
        return True
    return datetime.now(timezone.utc) - last >= _COOLDOWN


async def _eval_clause(
    db: AsyncSession,
    clause: dict[str, Any],
    *,
    context: dict[str, Any],
) -> bool:
    ctype = clause.get("type")
    if ctype == "gate_state":
        gate_id = UUID(str(clause.get("gate_id") or context.get("gate_id")))
        gate, _ = await _gate_device(db, gate_id)
        if gate is None:
            return False
        expected = str(clause.get("equals", "")).upper()
        return str(gate.reported_state).upper() == expected or (
            hasattr(gate.reported_state, "value")
            and gate.reported_state.value == expected
        )

    if ctype == "open_duration_sec":
        gate_id = UUID(str(clause.get("gate_id") or context.get("gate_id")))
        since = _open_since.get(gate_id)
        if since is None:
            return False
        gte = float(clause.get("gte", 0))
        return (datetime.now(timezone.utc) - since).total_seconds() >= gte

    if ctype == "device_connection":
        device_id = clause.get("device_id") or context.get("device_id")
        if device_id is None:
            return False
        device = await db.get(Device, UUID(str(device_id)))
        if device is None:
            return False
        expected = str(clause.get("equals", "")).upper()
        status = (
            device.connection_status.value
            if hasattr(device.connection_status, "value")
            else str(device.connection_status)
        )
        return status == expected

    if ctype == "sensor":
        gate_id = UUID(str(clause.get("gate_id") or context.get("gate_id")))
        _, device = await _gate_device(db, gate_id)
        if device is None:
            return False
        sensors = _sensors_dict(device)
        if sensors is None or clause.get("key") not in sensors:
            return False
        return bool(sensors.get(clause["key"])) is bool(clause.get("equals"))

    if ctype == "sensors_clear_for_close":
        gate_id = UUID(str(clause.get("gate_id") or context.get("gate_id")))
        _, device = await _gate_device(db, gate_id)
        if device is None:
            return False
        ok, _reason = sensors_clear_for_close(device)
        return ok

    return False


async def _conditions_match(
    db: AsyncSession,
    automation: Automation,
    *,
    context: dict[str, Any],
) -> bool:
    clauses = (automation.conditions or {}).get("all") or []
    if not clauses:
        return False
    for clause in clauses:
        if not await _eval_clause(db, clause, context=context):
            return False
    return True


async def _run_actions(
    db: AsyncSession,
    automation: Automation,
    *,
    context: dict[str, Any],
) -> None:
    for action in automation.actions or []:
        atype = action.get("type")
        if atype == "issue_command":
            gate_id = UUID(str(action["gate_id"]))
            cmd_action = CommandAction(str(action["action"]).upper())
            # Re-check close safety immediately before dispatch
            if cmd_action == CommandAction.CLOSE:
                _, device = await _gate_device(db, gate_id)
                if device is None:
                    raise RuntimeError("No device for CLOSE automation")
                ok, reason = sensors_clear_for_close(device)
                if not ok:
                    raise RuntimeError(f"CLOSE blocked by safety check: {reason}")
            await command_service.issue_gate_command(
                db,
                org_id=automation.organization_id,
                gate_id=gate_id,
                actor=None,
                actor_role=UserRole.ADMIN,
                payload=GateCommandRequest(
                    action=cmd_action,
                    expires_in=30,
                    params={"automation_id": str(automation.id)},
                ),
                source="automation",
            )
        elif atype == "record_event":
            gate_id = action.get("gate_id") or context.get("gate_id")
            device_id = action.get("device_id") or context.get("device_id")
            severity = Severity(str(action.get("severity", "INFO")).upper())
            db.add(
                DeviceEvent(
                    organization_id=automation.organization_id,
                    device_id=UUID(str(device_id)) if device_id else None,
                    gate_id=UUID(str(gate_id)) if gate_id else None,
                    event_type=str(action.get("event_type", "AUTOMATION_EVENT")),
                    severity=severity,
                    message=action.get("message"),
                    payload={
                        "automation_id": str(automation.id),
                        "context": context,
                    },
                    occurred_at=datetime.now(timezone.utc),
                )
            )
            await db.commit()


async def _execute(
    db: AsyncSession,
    automation: Automation,
    *,
    trigger_event: str,
    context: dict[str, Any],
) -> None:
    if not _cooldown_ok(automation.id):
        return
    if not await _conditions_match(db, automation, context=context):
        return

    _last_run[automation.id] = datetime.now(timezone.utc)
    success = True
    error: str | None = None
    try:
        await _run_actions(db, automation, context=context)
    except Exception as exc:
        success = False
        error = str(exc)
        logger.warning(
            "Automation %s failed trigger=%s err=%s",
            automation.id,
            trigger_event,
            exc,
        )

    db.add(
        AutomationExecution(
            automation_id=automation.id,
            success=success,
            error_message=error,
            trigger_event=trigger_event,
            context=context,
            executed_at=datetime.now(timezone.utc),
        )
    )
    await db.commit()

    try:
        from app.websockets.broadcast import publish

        await publish(
            automation.organization_id,
            "automation.executed",
            {
                "automation_id": str(automation.id),
                "success": success,
                "error_message": error,
                "trigger_event": trigger_event,
            },
        )
    except Exception:
        logger.exception("Failed to broadcast automation.executed")


async def evaluate_trigger(
    db: AsyncSession,
    *,
    trigger_event: str,
    org_id: UUID,
    context: dict[str, Any],
) -> None:
    automations = await _load_enabled(db, org_id)
    for automation in automations:
        try:
            await _execute(
                db,
                automation,
                trigger_event=trigger_event,
                context=context,
            )
        except Exception:
            logger.exception("Error evaluating automation %s", automation.id)


async def on_telemetry(
    db: AsyncSession,
    *,
    org_id: UUID,
    device_id: UUID,
    gate_ids: list[UUID],
) -> None:
    for gate_id in gate_ids:
        gate = await db.get(Gate, gate_id)
        if gate is not None:
            note_gate_state(gate_id, gate.reported_state)
        await evaluate_trigger(
            db,
            trigger_event="telemetry",
            org_id=org_id,
            context={"device_id": str(device_id), "gate_id": str(gate_id)},
        )


async def on_device_status(
    db: AsyncSession,
    *,
    org_id: UUID,
    device_id: UUID,
    connection: str,
) -> None:
    await evaluate_trigger(
        db,
        trigger_event="device_status",
        org_id=org_id,
        context={"device_id": str(device_id), "connection": connection},
    )


async def on_access_redeemed(
    *,
    org_id: UUID,
    gate_id: UUID,
    access_code_id: UUID,
) -> None:
    from app.db.session import get_session_factory

    Session = get_session_factory()
    async with Session() as db:
        await evaluate_trigger(
            db,
            trigger_event="access_redeemed",
            org_id=org_id,
            context={
                "gate_id": str(gate_id),
                "access_code_id": str(access_code_id),
            },
        )


async def tick_all() -> None:
    """Periodic evaluation for open-duration automations."""
    from app.db.session import get_session_factory

    Session = get_session_factory()
    async with Session() as db:
        result = await db.execute(
            select(Gate).options(selectinload(Gate.device_links))
        )
        for gate in result.scalars().all():
            note_gate_state(gate.id, gate.reported_state)
            org_id = await _org_for_gate(db, gate)
            await evaluate_trigger(
                db,
                trigger_event="tick",
                org_id=org_id,
                context={"gate_id": str(gate.id)},
            )


async def _org_for_gate(db: AsyncSession, gate: Gate) -> UUID:
    from app.models.organization import Site

    site = await db.get(Site, gate.site_id)
    if site is None:
        raise RuntimeError(f"Site missing for gate {gate.id}")
    return site.organization_id


_runner_task: asyncio.Task | None = None


async def start_runner(interval_sec: float = 5.0) -> None:
    global _runner_task

    async def _loop() -> None:
        while True:
            try:
                await tick_all()
            except Exception:
                logger.exception("Automation tick failed")
            await asyncio.sleep(interval_sec)

    _runner_task = asyncio.create_task(_loop())


async def stop_runner() -> None:
    global _runner_task
    if _runner_task is not None:
        _runner_task.cancel()
        try:
            await _runner_task
        except asyncio.CancelledError:
            pass
        _runner_task = None
