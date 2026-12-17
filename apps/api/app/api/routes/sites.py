"""Site endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Query

from app.api.deps import OrgAdmin, OrgMember, DbSession
from app.schemas.common import Page
from app.schemas.organization import SiteCreate, SiteOut, SiteUpdate
from app.services import org_service

router = APIRouter(prefix="/sites", tags=["sites"])


@router.get("", response_model=Page[SiteOut])
async def list_sites(
    db: DbSession,
    auth: OrgMember,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
) -> Page[SiteOut]:
    assert auth.membership is not None
    return await org_service.list_sites(
        db,
        auth.membership.organization_id,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=SiteOut, status_code=201)
async def create_site(
    payload: SiteCreate,
    db: DbSession,
    auth: OrgAdmin,
) -> SiteOut:
    assert auth.membership is not None
    return await org_service.create_site(
        db,
        org_id=auth.membership.organization_id,
        actor=auth.user,
        payload=payload,
    )


@router.get("/{site_id}", response_model=SiteOut)
async def get_site(
    site_id: UUID,
    db: DbSession,
    auth: OrgMember,
) -> SiteOut:
    assert auth.membership is not None
    site = await org_service.get_site_for_org(db, auth.membership.organization_id, site_id)
    return SiteOut.model_validate(site)


@router.patch("/{site_id}", response_model=SiteOut)
async def update_site(
    site_id: UUID,
    payload: SiteUpdate,
    db: DbSession,
    auth: OrgAdmin,
) -> SiteOut:
    assert auth.membership is not None
    return await org_service.update_site(
        db,
        org_id=auth.membership.organization_id,
        site_id=site_id,
        actor=auth.user,
        payload=payload,
    )
