"""Gate commands, fault injection, command history, and device events."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import OrgAdmin, OrgMember, DbSession, as_role
from app.models.enums import CommandStatus, UserRole
from app.schemas.command import (
    CommandOut,
    DeviceEventOut,
    FaultInjectRequest,
    GateCommandRequest,
)
from app.schemas.common import Page
from app.services import command_service

router = APIRouter(tags=["commands"])


@router.post("/gates/{gate_id}/commands", response_model=CommandOut, status_code=202)
async def issue_command(
    gate_id: UUID,
    payload: GateCommandRequest,
    db: DbSession,
    auth: OrgMember,
) -> CommandOut:
    assert auth.membership is not None
    return await command_service.issue_gate_command(
        db,
        org_id=auth.membership.organization_id,
        gate_id=gate_id,
        actor=auth.user,
        actor_role=as_role(auth.membership.role),
        payload=payload,
    )


@router.post("/gates/{gate_id}/faults", response_model=CommandOut, status_code=202)
async def inject_fault(
    gate_id: UUID,
    payload: FaultInjectRequest,
    db: DbSession,
    auth: OrgAdmin,
) -> CommandOut:
    assert auth.membership is not None
    return await command_service.inject_fault(
        db,
        org_id=auth.membership.organization_id,
        gate_id=gate_id,
        actor=auth.user,
        actor_role=as_role(auth.membership.role),
        fault=payload.fault,
        expires_in=payload.expires_in,
    )


@router.get("/commands", response_model=Page[CommandOut])
async def list_commands(
    db: DbSession,
    auth: OrgMember,
    gate_id: UUID | None = None,
    device_id: UUID | None = None,
    status: CommandStatus | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Page[CommandOut]:
    assert auth.membership is not None
    return await command_service.list_commands(
        db,
        org_id=auth.membership.organization_id,
        gate_id=gate_id,
        device_id=device_id,
        status=status,
        page=page,
        page_size=page_size,
    )


@router.get("/commands/{command_id}", response_model=CommandOut)
async def get_command(
    command_id: UUID,
    db: DbSession,
    auth: OrgMember,
) -> CommandOut:
    assert auth.membership is not None
    return await command_service.get_command(
        db,
        org_id=auth.membership.organization_id,
        command_id=command_id,
    )


@router.get("/events", response_model=Page[DeviceEventOut])
async def list_events(
    db: DbSession,
    auth: OrgMember,
    gate_id: UUID | None = None,
    device_id: UUID | None = None,
    event_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
) -> Page[DeviceEventOut]:
    assert auth.membership is not None
    return await command_service.list_events(
        db,
        org_id=auth.membership.organization_id,
        gate_id=gate_id,
        device_id=device_id,
        event_type=event_type,
        page=page,
        page_size=page_size,
    )
