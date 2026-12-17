"""Gate CRUD and device linking."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import conflict, not_found
from app.models.device import Device
from app.models.enums import GateState
from app.models.gate import Gate, GateDevice
from app.models.user import User
from app.schemas.common import Page, page_meta
from app.schemas.gate import GateCreate, GateOut, GateUpdate, LinkDeviceRequest
from app.services.audit import write_audit
from app.services.org_service import get_site_for_org


def _gate_out(gate: Gate) -> GateOut:
    primary = next((link.device_id for link in gate.device_links if link.is_primary), None)
    if primary is None and gate.device_links:
        primary = gate.device_links[0].device_id
    return GateOut(
        id=gate.id,
        site_id=gate.site_id,
        name=gate.name,
        description=gate.description,
        reported_state=gate.reported_state,
        position_pct=gate.position_pct,
        is_active=gate.is_active,
        created_at=gate.created_at,
        updated_at=gate.updated_at,
        primary_device_id=primary,
    )


async def create_gate(
    db: AsyncSession,
    *,
    org_id: UUID,
    site_id: UUID,
    actor: User,
    payload: GateCreate,
) -> GateOut:
    await get_site_for_org(db, org_id, site_id)
    gate = Gate(
        site_id=site_id,
        name=payload.name.strip(),
        description=payload.description,
        reported_state=GateState.UNKNOWN,
    )
    db.add(gate)
    await db.flush()

    if payload.device_id is not None:
        device = await _get_org_device(db, org_id, payload.device_id)
        db.add(
            GateDevice(
                gate_id=gate.id,
                device_id=device.id,
                is_primary=True,
            )
        )

    await write_audit(
        db,
        action="gate.created",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="gate",
        resource_id=str(gate.id),
    )
    await db.commit()

    result = await db.execute(
        select(Gate)
        .where(Gate.id == gate.id)
        .options(selectinload(Gate.device_links))
    )
    gate = result.scalar_one()
    return _gate_out(gate)


async def list_gates(
    db: AsyncSession,
    *,
    org_id: UUID,
    site_id: UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> Page[GateOut]:
    # Scope gates to org via site join
    from app.models.organization import Site

    query = (
        select(Gate)
        .join(Site, Gate.site_id == Site.id)
        .where(Site.organization_id == org_id)
        .options(selectinload(Gate.device_links))
    )
    count_query = (
        select(func.count())
        .select_from(Gate)
        .join(Site, Gate.site_id == Site.id)
        .where(Site.organization_id == org_id)
    )
    if site_id is not None:
        query = query.where(Gate.site_id == site_id)
        count_query = count_query.where(Gate.site_id == site_id)

    total = (await db.execute(count_query)).scalar_one()
    result = await db.execute(
        query.order_by(Gate.name).offset((page - 1) * page_size).limit(page_size)
    )
    items = [_gate_out(g) for g in result.scalars().unique().all()]
    return Page(items=items, meta=page_meta(total, page, page_size))


async def get_gate_for_org(db: AsyncSession, org_id: UUID, gate_id: UUID) -> Gate:
    from app.models.organization import Site

    result = await db.execute(
        select(Gate)
        .join(Site, Gate.site_id == Site.id)
        .where(Gate.id == gate_id, Site.organization_id == org_id)
        .options(selectinload(Gate.device_links))
    )
    gate = result.scalar_one_or_none()
    if gate is None:
        raise not_found("Gate")
    return gate


async def update_gate(
    db: AsyncSession,
    *,
    org_id: UUID,
    gate_id: UUID,
    actor: User,
    payload: GateUpdate,
) -> GateOut:
    gate = await get_gate_for_org(db, org_id, gate_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(gate, key, value.strip() if isinstance(value, str) else value)
    await write_audit(
        db,
        action="gate.updated",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="gate",
        resource_id=str(gate.id),
    )
    await db.commit()
    await db.refresh(gate)
    return _gate_out(gate)


async def link_device(
    db: AsyncSession,
    *,
    org_id: UUID,
    gate_id: UUID,
    actor: User,
    payload: LinkDeviceRequest,
) -> GateOut:
    gate = await get_gate_for_org(db, org_id, gate_id)
    device = await _get_org_device(db, org_id, payload.device_id)

    existing = await db.execute(
        select(GateDevice).where(
            GateDevice.gate_id == gate.id,
            GateDevice.device_id == device.id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise conflict("Device already linked to this gate")

    if payload.is_primary:
        for link in gate.device_links:
            link.is_primary = False

    db.add(
        GateDevice(
            gate_id=gate.id,
            device_id=device.id,
            is_primary=payload.is_primary,
            role_label=payload.role_label,
        )
    )
    await write_audit(
        db,
        action="gate.device_linked",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="gate",
        resource_id=str(gate.id),
        metadata={"device_id": str(device.id)},
    )
    await db.commit()
    return _gate_out(await get_gate_for_org(db, org_id, gate_id))


async def _get_org_device(db: AsyncSession, org_id: UUID, device_id: UUID) -> Device:
    result = await db.execute(
        select(Device).where(Device.id == device_id, Device.organization_id == org_id)
    )
    device = result.scalar_one_or_none()
    if device is None:
        raise not_found("Device")
    return device
