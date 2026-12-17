"""Organization, site, and membership services."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import conflict, forbidden, not_found
from app.core.security import hash_password
from app.models.enums import ROLE_RANK, UserRole
from app.models.organization import Organization, Site
from app.models.user import OrganizationMembership, User
from app.schemas.common import Page, page_meta
from app.schemas.organization import (
    OrganizationCreate,
    OrganizationOut,
    OrganizationUpdate,
    SiteCreate,
    SiteOut,
    SiteUpdate,
)
from app.schemas.user import InviteMemberRequest, MemberOut
from app.services.audit import write_audit
from app.services.slugs import slugify


async def list_user_organizations(db: AsyncSession, user: User) -> list[OrganizationOut]:
    if user.is_superuser:
        result = await db.execute(select(Organization).order_by(Organization.name))
        return [OrganizationOut.model_validate(o) for o in result.scalars().all()]

    result = await db.execute(
        select(Organization)
        .join(OrganizationMembership)
        .where(OrganizationMembership.user_id == user.id)
        .order_by(Organization.name)
    )
    return [OrganizationOut.model_validate(o) for o in result.scalars().all()]


async def create_organization(
    db: AsyncSession,
    user: User,
    payload: OrganizationCreate,
) -> OrganizationOut:
    slug_base = slugify(payload.name)
    slug = slug_base
    n = 1
    while True:
        exists = await db.execute(select(Organization.id).where(Organization.slug == slug))
        if exists.scalar_one_or_none() is None:
            break
        n += 1
        slug = f"{slug_base}-{n}"

    org = Organization(name=payload.name.strip(), slug=slug, description=payload.description)
    db.add(org)
    await db.flush()
    db.add(
        OrganizationMembership(
            organization_id=org.id,
            user_id=user.id,
            role=UserRole.OWNER,
        )
    )
    await write_audit(
        db,
        action="organization.created",
        actor_user_id=user.id,
        organization_id=org.id,
        resource_type="organization",
        resource_id=str(org.id),
    )
    await db.commit()
    await db.refresh(org)
    return OrganizationOut.model_validate(org)


async def get_organization(db: AsyncSession, org_id: UUID) -> Organization:
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    org = result.scalar_one_or_none()
    if org is None:
        raise not_found("Organization")
    return org


async def update_organization(
    db: AsyncSession,
    *,
    org_id: UUID,
    actor: User,
    payload: OrganizationUpdate,
) -> OrganizationOut:
    org = await get_organization(db, org_id)
    if payload.name is not None:
        org.name = payload.name.strip()
    if payload.description is not None:
        org.description = payload.description
    await write_audit(
        db,
        action="organization.updated",
        actor_user_id=actor.id,
        organization_id=org.id,
        resource_type="organization",
        resource_id=str(org.id),
    )
    await db.commit()
    await db.refresh(org)
    return OrganizationOut.model_validate(org)


async def list_members(db: AsyncSession, org_id: UUID) -> list[MemberOut]:
    result = await db.execute(
        select(OrganizationMembership)
        .where(OrganizationMembership.organization_id == org_id)
        .options(selectinload(OrganizationMembership.user))
        .order_by(OrganizationMembership.created_at)
    )
    items: list[MemberOut] = []
    for m in result.scalars().all():
        items.append(
            MemberOut(
                id=m.id,
                user_id=m.user_id,
                email=m.user.email,
                full_name=m.user.full_name,
                role=m.role,
                created_at=m.created_at,
            )
        )
    return items


async def invite_member(
    db: AsyncSession,
    *,
    org_id: UUID,
    actor: User,
    payload: InviteMemberRequest,
) -> MemberOut:
    if payload.role == UserRole.OWNER:
        raise forbidden("Cannot invite as OWNER; transfer ownership separately")

    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()
    if user is None:
        user = User(
            email=payload.email.lower(),
            full_name=payload.full_name.strip(),
            hashed_password=hash_password(payload.password),
        )
        db.add(user)
        await db.flush()
    else:
        existing = await db.execute(
            select(OrganizationMembership).where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.user_id == user.id,
            )
        )
        if existing.scalar_one_or_none() is not None:
            raise conflict("User is already a member")

    membership = OrganizationMembership(
        organization_id=org_id,
        user_id=user.id,
        role=payload.role,
    )
    db.add(membership)
    await db.flush()
    await write_audit(
        db,
        action="organization.member_invited",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="user",
        resource_id=str(user.id),
        metadata={"role": payload.role.value},
    )
    await db.commit()
    await db.refresh(membership)
    return MemberOut(
        id=membership.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=membership.role,
        created_at=membership.created_at,
    )


async def update_member_role(
    db: AsyncSession,
    *,
    org_id: UUID,
    membership_id: UUID,
    actor: User,
    new_role: UserRole,
) -> MemberOut:
    result = await db.execute(
        select(OrganizationMembership)
        .where(
            OrganizationMembership.id == membership_id,
            OrganizationMembership.organization_id == org_id,
        )
        .options(selectinload(OrganizationMembership.user))
    )
    membership = result.scalar_one_or_none()
    if membership is None:
        raise not_found("Membership")

    if membership.role == UserRole.OWNER and new_role != UserRole.OWNER:
        owners = await db.execute(
            select(func.count())
            .select_from(OrganizationMembership)
            .where(
                OrganizationMembership.organization_id == org_id,
                OrganizationMembership.role == UserRole.OWNER,
            )
        )
        if (owners.scalar_one() or 0) <= 1:
            raise forbidden("Cannot demote the last OWNER")

    membership.role = new_role
    await write_audit(
        db,
        action="organization.member_role_updated",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="membership",
        resource_id=str(membership.id),
        metadata={"role": new_role.value},
    )
    await db.commit()
    await db.refresh(membership)
    return MemberOut(
        id=membership.id,
        user_id=membership.user_id,
        email=membership.user.email,
        full_name=membership.user.full_name,
        role=membership.role,
        created_at=membership.created_at,
    )


async def create_site(
    db: AsyncSession,
    *,
    org_id: UUID,
    actor: User,
    payload: SiteCreate,
) -> SiteOut:
    await get_organization(db, org_id)
    site = Site(
        organization_id=org_id,
        name=payload.name.strip(),
        address=payload.address,
        timezone=payload.timezone,
        description=payload.description,
    )
    db.add(site)
    await db.flush()
    await write_audit(
        db,
        action="site.created",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="site",
        resource_id=str(site.id),
    )
    await db.commit()
    await db.refresh(site)
    return SiteOut.model_validate(site)


async def list_sites(
    db: AsyncSession,
    org_id: UUID,
    *,
    page: int = 1,
    page_size: int = 20,
) -> Page[SiteOut]:
    total = (
        await db.execute(
            select(func.count()).select_from(Site).where(Site.organization_id == org_id)
        )
    ).scalar_one()
    result = await db.execute(
        select(Site)
        .where(Site.organization_id == org_id)
        .order_by(Site.name)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [SiteOut.model_validate(s) for s in result.scalars().all()]
    return Page(items=items, meta=page_meta(total, page, page_size))


async def get_site_for_org(db: AsyncSession, org_id: UUID, site_id: UUID) -> Site:
    result = await db.execute(
        select(Site).where(Site.id == site_id, Site.organization_id == org_id)
    )
    site = result.scalar_one_or_none()
    if site is None:
        raise not_found("Site")
    return site


async def update_site(
    db: AsyncSession,
    *,
    org_id: UUID,
    site_id: UUID,
    actor: User,
    payload: SiteUpdate,
) -> SiteOut:
    site = await get_site_for_org(db, org_id, site_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(site, key, value.strip() if isinstance(value, str) else value)
    await write_audit(
        db,
        action="site.updated",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="site",
        resource_id=str(site.id),
    )
    await db.commit()
    await db.refresh(site)
    return SiteOut.model_validate(site)


def assert_can_manage_role(actor_role: UserRole, target_role: UserRole) -> None:
    if ROLE_RANK[actor_role] < ROLE_RANK[UserRole.ADMIN]:
        raise forbidden()
    if target_role == UserRole.OWNER and actor_role != UserRole.OWNER:
        raise forbidden("Only OWNER can assign OWNER")
