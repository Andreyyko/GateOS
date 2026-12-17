"""User membership listing for current org context."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter

from app.api.deps import OrgAdmin, OrgOwner, DbSession
from app.models.enums import UserRole
from app.schemas.user import InviteMemberRequest, MemberOut, UpdateMemberRoleRequest
from app.services import org_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/members", response_model=list[MemberOut])
async def list_members(db: DbSession, auth: OrgAdmin) -> list[MemberOut]:
    assert auth.membership is not None
    return await org_service.list_members(db, auth.membership.organization_id)


@router.post("/members", response_model=MemberOut, status_code=201)
async def invite_member(
    payload: InviteMemberRequest,
    db: DbSession,
    auth: OrgAdmin,
) -> MemberOut:
    assert auth.membership is not None
    org_service.assert_can_manage_role(auth.membership.role, payload.role)
    return await org_service.invite_member(
        db,
        org_id=auth.membership.organization_id,
        actor=auth.user,
        payload=payload,
    )


@router.patch("/members/{membership_id}", response_model=MemberOut)
async def update_member_role(
    membership_id: UUID,
    payload: UpdateMemberRoleRequest,
    db: DbSession,
    auth: OrgOwner,
) -> MemberOut:
    assert auth.membership is not None
    return await org_service.update_member_role(
        db,
        org_id=auth.membership.organization_id,
        membership_id=membership_id,
        actor=auth.user,
        new_role=payload.role,
    )
