"""Device registry endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import OrgAdmin, OrgMember, DbSession
from app.models.enums import ConnectionStatus
from app.schemas.common import Page
from app.schemas.device import (
    DeviceCreate,
    DeviceDiagnosticsOut,
    DeviceOut,
    DeviceUpdate,
)
from app.services import device_service

router = APIRouter(prefix="/devices", tags=["devices"])


@router.get("", response_model=Page[DeviceOut])
async def list_devices(
    db: DbSession,
    auth: OrgMember,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    connection_status: ConnectionStatus | None = None,
) -> Page[DeviceOut]:
    assert auth.membership is not None
    return await device_service.list_devices(
        db,
        auth.membership.organization_id,
        page=page,
        page_size=page_size,
        connection_status=connection_status,
    )


@router.post("", response_model=DeviceOut, status_code=201)
async def register_device(
    payload: DeviceCreate,
    db: DbSession,
    auth: OrgAdmin,
) -> DeviceOut:
    assert auth.membership is not None
    return await device_service.create_device(
        db,
        org_id=auth.membership.organization_id,
        actor=auth.user,
        payload=payload,
    )


@router.get("/{device_id}", response_model=DeviceOut)
async def get_device(
    device_id: UUID,
    db: DbSession,
    auth: OrgMember,
) -> DeviceOut:
    assert auth.membership is not None
    device = await device_service.get_device_for_org(
        db, auth.membership.organization_id, device_id
    )
    return DeviceOut.model_validate(device)


@router.patch("/{device_id}", response_model=DeviceOut)
async def update_device(
    device_id: UUID,
    payload: DeviceUpdate,
    db: DbSession,
    auth: OrgAdmin,
) -> DeviceOut:
    assert auth.membership is not None
    return await device_service.update_device(
        db,
        org_id=auth.membership.organization_id,
        device_id=device_id,
        actor=auth.user,
        payload=payload,
    )


@router.get("/{device_id}/diagnostics", response_model=DeviceDiagnosticsOut)
async def diagnostics(
    device_id: UUID,
    db: DbSession,
    auth: OrgMember,
) -> DeviceDiagnosticsOut:
    assert auth.membership is not None
    return await device_service.device_diagnostics(
        db,
        org_id=auth.membership.organization_id,
        device_id=device_id,
    )
