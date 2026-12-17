"""Automation CRUD and execution history."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import OrgAdmin, OrgMember, DbSession
from app.schemas.automation import (
    AutomationCreate,
    AutomationExecutionOut,
    AutomationOut,
    AutomationUpdate,
)
from app.schemas.common import MessageOut, Page
from app.services import automation_service

router = APIRouter(prefix="/automations", tags=["automations"])


@router.post("", response_model=AutomationOut, status_code=201)
async def create_automation(
    payload: AutomationCreate,
    db: DbSession,
    auth: OrgAdmin,
) -> AutomationOut:
    assert auth.membership is not None
    return await automation_service.create_automation(
        db,
        org_id=auth.membership.organization_id,
        actor=auth.user,
        payload=payload,
    )


@router.get("", response_model=Page[AutomationOut])
async def list_automations(
    db: DbSession,
    auth: OrgMember,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
) -> Page[AutomationOut]:
    assert auth.membership is not None
    return await automation_service.list_automations(
        db,
        org_id=auth.membership.organization_id,
        page=page,
        page_size=page_size,
    )


@router.get("/executions", response_model=Page[AutomationExecutionOut])
async def list_executions(
    db: DbSession,
    auth: OrgMember,
    automation_id: UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
) -> Page[AutomationExecutionOut]:
    assert auth.membership is not None
    return await automation_service.list_executions(
        db,
        org_id=auth.membership.organization_id,
        automation_id=automation_id,
        page=page,
        page_size=page_size,
    )


@router.get("/{automation_id}", response_model=AutomationOut)
async def get_automation(
    automation_id: UUID,
    db: DbSession,
    auth: OrgMember,
) -> AutomationOut:
    assert auth.membership is not None
    return await automation_service.get_automation(
        db,
        org_id=auth.membership.organization_id,
        automation_id=automation_id,
    )


@router.patch("/{automation_id}", response_model=AutomationOut)
async def update_automation(
    automation_id: UUID,
    payload: AutomationUpdate,
    db: DbSession,
    auth: OrgAdmin,
) -> AutomationOut:
    assert auth.membership is not None
    return await automation_service.update_automation(
        db,
        org_id=auth.membership.organization_id,
        automation_id=automation_id,
        actor=auth.user,
        payload=payload,
    )


@router.delete("/{automation_id}", response_model=MessageOut)
async def delete_automation(
    automation_id: UUID,
    db: DbSession,
    auth: OrgAdmin,
) -> MessageOut:
    assert auth.membership is not None
    await automation_service.delete_automation(
        db,
        org_id=auth.membership.organization_id,
        automation_id=automation_id,
        actor=auth.user,
    )
    return MessageOut(message="deleted")
