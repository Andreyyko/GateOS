"""Gate endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import OrgAdmin, OrgMember, DbSession
from app.schemas.common import Page
from app.schemas.gate import GateCreate, GateOut, GateUpdate, LinkDeviceRequest
from app.services import gate_service

router = APIRouter(prefix="/gates", tags=["gates"])


@router.get("", response_model=Page[GateOut])
async def list_gates(
    db: DbSession,
    auth: OrgMember,
    site_id: UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Page[GateOut]:
    assert auth.membership is not None
    return await gate_service.list_gates(
        db,
        org_id=auth.membership.organization_id,
        site_id=site_id,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=GateOut, status_code=201)
async def create_gate(
    payload: GateCreate,
    db: DbSession,
    auth: OrgAdmin,
    site_id: UUID = Query(..., description="Site that owns the gate"),
) -> GateOut:
    assert auth.membership is not None
    return await gate_service.create_gate(
        db,
        org_id=auth.membership.organization_id,
        site_id=site_id,
        actor=auth.user,
        payload=payload,
    )


@router.get("/{gate_id}", response_model=GateOut)
async def get_gate(
    gate_id: UUID,
    db: DbSession,
    auth: OrgMember,
) -> GateOut:
    assert auth.membership is not None
    gate = await gate_service.get_gate_for_org(db, auth.membership.organization_id, gate_id)
    from app.services.gate_service import _gate_out

    return _gate_out(gate)


@router.patch("/{gate_id}", response_model=GateOut)
async def update_gate(
    gate_id: UUID,
    payload: GateUpdate,
    db: DbSession,
    auth: OrgAdmin,
) -> GateOut:
    assert auth.membership is not None
    return await gate_service.update_gate(
        db,
        org_id=auth.membership.organization_id,
        gate_id=gate_id,
        actor=auth.user,
        payload=payload,
    )


@router.post("/{gate_id}/devices", response_model=GateOut, status_code=201)
async def link_device(
    gate_id: UUID,
    payload: LinkDeviceRequest,
    db: DbSession,
    auth: OrgAdmin,
) -> GateOut:
    assert auth.membership is not None
    return await gate_service.link_device(
        db,
        org_id=auth.membership.organization_id,
        gate_id=gate_id,
        actor=auth.user,
        payload=payload,
    )
