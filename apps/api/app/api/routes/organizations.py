"""Organization endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, OrgOwner
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationOut,
    OrganizationUpdate,
)
from app.services import org_service

router = APIRouter(prefix="/organizations", tags=["organizations"])


@router.get("", response_model=list[OrganizationOut])
async def list_organizations(db: DbSession, user: CurrentUser) -> list[OrganizationOut]:
    return await org_service.list_user_organizations(db, user)


@router.post("", response_model=OrganizationOut, status_code=201)
async def create_organization(
    payload: OrganizationCreate,
    db: DbSession,
    user: CurrentUser,
) -> OrganizationOut:
    return await org_service.create_organization(db, user, payload)


@router.get("/{organization_id}", response_model=OrganizationOut)
async def get_organization(
    organization_id: UUID,
    db: DbSession,
    user: CurrentUser,
) -> OrganizationOut:
    # Membership check
    from app.api.deps import get_membership

    await get_membership(db, user, organization_id)
    org = await org_service.get_organization(db, organization_id)
    return OrganizationOut.model_validate(org)


@router.patch("/{organization_id}", response_model=OrganizationOut)
async def update_organization(
    organization_id: UUID,
    payload: OrganizationUpdate,
    db: DbSession,
    auth: OrgOwner,
) -> OrganizationOut:
    assert auth.membership is not None
    if auth.membership.organization_id != organization_id:
        # Header org must match path
        from app.core.errors import forbidden

        raise forbidden("Organization mismatch")
    return await org_service.update_organization(
        db,
        org_id=organization_id,
        actor=auth.user,
        payload=payload,
    )
