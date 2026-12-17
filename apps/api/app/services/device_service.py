"""Device registry services."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import conflict, not_found
from app.models.device import Device
from app.models.enums import ConnectionStatus, GateState
from app.models.gate import GateDevice
from app.models.user import User
from app.schemas.common import Page, page_meta
from app.schemas.device import (
    DeviceCreate,
    DeviceDiagnosticsOut,
    DeviceOut,
    DeviceUpdate,
)
from app.services.audit import write_audit
from app.services.gate_service import get_gate_for_org

HEARTBEAT_STALE_AFTER = timedelta(seconds=30)


def _device_out(device: Device) -> DeviceOut:
    return DeviceOut.model_validate(device)


async def create_device(
    db: AsyncSession,
    *,
    org_id: UUID,
    actor: User,
    payload: DeviceCreate,
) -> DeviceOut:
    existing = await db.execute(
        select(Device).where(Device.external_id == payload.external_id)
    )
    if existing.scalar_one_or_none() is not None:
        raise conflict("Device external_id already registered")

    device = Device(
        organization_id=org_id,
        external_id=payload.external_id,
        name=payload.name.strip(),
        device_type=payload.device_type,
        firmware_version=payload.firmware_version,
        hardware_model=payload.hardware_model,
        connection_status=ConnectionStatus.UNKNOWN,
        reported_state=GateState.UNKNOWN,
        capabilities=payload.capabilities,
        metadata_json=payload.metadata,
    )
    db.add(device)
    await db.flush()

    if payload.gate_id is not None:
        gate = await get_gate_for_org(db, org_id, payload.gate_id)
        db.add(
            GateDevice(
                gate_id=gate.id,
                device_id=device.id,
                is_primary=True,
            )
        )

    await write_audit(
        db,
        action="device.registered",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="device",
        resource_id=str(device.id),
        metadata={"external_id": device.external_id},
    )
    await db.commit()
    await db.refresh(device)
    return _device_out(device)


async def list_devices(
    db: AsyncSession,
    org_id: UUID,
    *,
    page: int = 1,
    page_size: int = 20,
    connection_status: ConnectionStatus | None = None,
) -> Page[DeviceOut]:
    query = select(Device).where(Device.organization_id == org_id)
    count_query = (
        select(func.count()).select_from(Device).where(Device.organization_id == org_id)
    )
    if connection_status is not None:
        query = query.where(Device.connection_status == connection_status)
        count_query = count_query.where(Device.connection_status == connection_status)

    total = (await db.execute(count_query)).scalar_one()
    result = await db.execute(
        query.order_by(Device.name).offset((page - 1) * page_size).limit(page_size)
    )
    items = [_device_out(d) for d in result.scalars().all()]
    return Page(items=items, meta=page_meta(total, page, page_size))


async def get_device_for_org(db: AsyncSession, org_id: UUID, device_id: UUID) -> Device:
    result = await db.execute(
        select(Device)
        .where(Device.id == device_id, Device.organization_id == org_id)
        .options(selectinload(Device.gate_links))
    )
    device = result.scalar_one_or_none()
    if device is None:
        raise not_found("Device")
    return device


async def update_device(
    db: AsyncSession,
    *,
    org_id: UUID,
    device_id: UUID,
    actor: User,
    payload: DeviceUpdate,
) -> DeviceOut:
    device = await get_device_for_org(db, org_id, device_id)
    data = payload.model_dump(exclude_unset=True)
    if "metadata" in data:
        device.metadata_json = data.pop("metadata")
    for key, value in data.items():
        setattr(device, key, value.strip() if isinstance(value, str) else value)
    await write_audit(
        db,
        action="device.updated",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="device",
        resource_id=str(device.id),
    )
    await db.commit()
    await db.refresh(device)
    return _device_out(device)


def effective_ui_state(device: Device) -> GateState:
    """Never treat a disconnected device as still in its last physical state."""
    if device.connection_status != ConnectionStatus.ONLINE:
        return GateState.UNKNOWN
    if device.last_heartbeat_at is None:
        return GateState.UNKNOWN
    hb = device.last_heartbeat_at
    if hb.tzinfo is None:
        hb = hb.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - hb > HEARTBEAT_STALE_AFTER:
        return GateState.UNKNOWN
    return device.reported_state


async def device_diagnostics(
    db: AsyncSession,
    *,
    org_id: UUID,
    device_id: UUID,
) -> DeviceDiagnosticsOut:
    device = await get_device_for_org(db, org_id, device_id)
    linked = [link.gate_id for link in device.gate_links]
    notes: list[str] = []
    stale = False
    if device.connection_status != ConnectionStatus.ONLINE:
        notes.append("Device is not ONLINE; UI state must be UNKNOWN.")
        stale = True
    elif device.last_heartbeat_at is None:
        notes.append("No heartbeat received yet.")
        stale = True
    else:
        hb = device.last_heartbeat_at
        if hb.tzinfo is None:
            hb = hb.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - hb > HEARTBEAT_STALE_AFTER:
            notes.append("Heartbeat is stale.")
            stale = True
    if device.last_error:
        notes.append(f"Last error: {device.last_error}")

    return DeviceDiagnosticsOut(
        device=_device_out(device),
        linked_gate_ids=linked,
        heartbeat_stale=stale,
        effective_ui_state=effective_ui_state(device),
        notes=notes,
    )
