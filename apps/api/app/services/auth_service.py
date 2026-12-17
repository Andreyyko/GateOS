"""Authentication and registration."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import bad_request, conflict, unauthorized
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    safe_decode_token,
    verify_password,
)
from app.models.enums import UserRole
from app.models.organization import Organization
from app.models.user import OrganizationMembership, User
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserOut
from app.services.audit import write_audit
from app.services.slugs import slugify


async def _unique_slug(db: AsyncSession, base: str) -> str:
    slug = slugify(base)
    candidate = slug
    n = 1
    while True:
        exists = await db.execute(select(Organization.id).where(Organization.slug == candidate))
        if exists.scalar_one_or_none() is None:
            return candidate
        n += 1
        candidate = f"{slug}-{n}"


async def register_user(db: AsyncSession, payload: RegisterRequest) -> TokenResponse:
    existing = await db.execute(select(User).where(User.email == payload.email.lower()))
    if existing.scalar_one_or_none() is not None:
        raise conflict("Email already registered")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    await db.flush()

    org = Organization(
        name=payload.organization_name.strip(),
        slug=await _unique_slug(db, payload.organization_name),
    )
    db.add(org)
    await db.flush()

    membership = OrganizationMembership(
        organization_id=org.id,
        user_id=user.id,
        role=UserRole.OWNER,
    )
    db.add(membership)
    await write_audit(
        db,
        action="user.registered",
        actor_user_id=user.id,
        organization_id=org.id,
        resource_type="user",
        resource_id=str(user.id),
        message="User registered and organization created",
    )
    await db.commit()
    await db.refresh(user)

    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
        user=UserOut.model_validate(user),
    )


async def login_user(db: AsyncSession, payload: LoginRequest) -> TokenResponse:
    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise unauthorized("Invalid email or password")
    if not user.is_active:
        raise unauthorized("User account is inactive")

    await write_audit(
        db,
        action="user.login",
        actor_user_id=user.id,
        resource_type="user",
        resource_id=str(user.id),
        message="User logged in",
    )
    await db.commit()

    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
        user=UserOut.model_validate(user),
    )


async def refresh_tokens(db: AsyncSession, refresh_token: str) -> TokenResponse:
    payload = safe_decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise unauthorized("Invalid refresh token")
    from uuid import UUID

    try:
        user_id = UUID(payload["sub"])
    except (KeyError, ValueError) as exc:
        raise unauthorized("Invalid refresh token") from exc

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise unauthorized("User inactive or not found")

    return TokenResponse(
        access_token=create_access_token(user.id),
        refresh_token=create_refresh_token(user.id),
        user=UserOut.model_validate(user),
    )


async def change_password(
    db: AsyncSession,
    user: User,
    *,
    current_password: str,
    new_password: str,
) -> None:
    if not verify_password(current_password, user.hashed_password):
        raise bad_request("Current password is incorrect")
    if len(new_password) < 8:
        raise bad_request("New password must be at least 8 characters")
    user.hashed_password = hash_password(new_password)
    await write_audit(
        db,
        action="user.password_changed",
        actor_user_id=user.id,
        resource_type="user",
        resource_id=str(user.id),
    )
    await db.commit()
