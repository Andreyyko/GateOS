"""Access code management and redemption."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query, Request

from app.api.deps import OrgAdmin, OrgMember, DbSession, as_role
from app.schemas.access import (
    AccessAttemptOut,
    AccessCodeCreate,
    AccessCodeCreated,
    AccessCodeOut,
    AccessRedeemRequest,
    AccessRedeemResponse,
)
from app.schemas.common import Page
from app.services import access_service

router = APIRouter(prefix="/access", tags=["access"])


@router.post("/codes", response_model=AccessCodeCreated, status_code=201)
async def create_code(
    payload: AccessCodeCreate,
    db: DbSession,
    auth: OrgAdmin,
) -> AccessCodeCreated:
    assert auth.membership is not None
    return await access_service.create_access_code(
        db,
        org_id=auth.membership.organization_id,
        actor=auth.user,
        payload=payload,
    )


@router.get("/codes", response_model=Page[AccessCodeOut])
async def list_codes(
    db: DbSession,
    auth: OrgMember,
    include_revoked: bool = False,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
) -> Page[AccessCodeOut]:
    assert auth.membership is not None
    return await access_service.list_access_codes(
        db,
        org_id=auth.membership.organization_id,
        include_revoked=include_revoked,
        page=page,
        page_size=page_size,
    )


@router.post("/codes/{code_id}/revoke", response_model=AccessCodeOut)
async def revoke_code(
    code_id: UUID,
    db: DbSession,
    auth: OrgAdmin,
) -> AccessCodeOut:
    assert auth.membership is not None
    return await access_service.revoke_access_code(
        db,
        org_id=auth.membership.organization_id,
        code_id=code_id,
        actor=auth.user,
    )


@router.get("/attempts", response_model=Page[AccessAttemptOut])
async def list_attempts(
    db: DbSession,
    auth: OrgMember,
    access_code_id: UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
) -> Page[AccessAttemptOut]:
    assert auth.membership is not None
    return await access_service.list_access_attempts(
        db,
        org_id=auth.membership.organization_id,
        access_code_id=access_code_id,
        page=page,
        page_size=page_size,
    )


@router.post("/redeem", response_model=AccessRedeemResponse)
async def redeem(
    payload: AccessRedeemRequest,
    request: Request,
    db: DbSession,
    auth: OrgMember,
) -> AccessRedeemResponse:
    assert auth.membership is not None
    ip = request.client.host if request.client else None
    return await access_service.redeem_access_code(
        db,
        org_id=auth.membership.organization_id,
        actor=auth.user,
        actor_role=as_role(auth.membership.role),
        payload=payload,
        ip_address=ip,
    )
