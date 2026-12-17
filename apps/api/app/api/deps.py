"""FastAPI dependencies: auth and authorization."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.errors import forbidden, unauthorized
from app.core.security import safe_decode_token
from app.db.session import get_db
from app.models.enums import ROLE_RANK, UserRole
from app.models.user import OrganizationMembership, User

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[AsyncSession, Depends(get_db)]


def as_role(value: UserRole | str) -> UserRole:
    return value if isinstance(value, UserRole) else UserRole(value)


@dataclass
class AuthContext:
    user: User
    membership: OrganizationMembership | None = None

    @property
    def user_id(self) -> UUID:
        return self.user.id

    @property
    def role(self) -> UserRole | None:
        if self.membership is None:
            return None
        return as_role(self.membership.role)


async def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized()
    payload = safe_decode_token(credentials.credentials)
    if not payload or payload.get("type") != "access":
        raise unauthorized("Invalid or expired token")
    sub = payload.get("sub")
    if not sub:
        raise unauthorized("Invalid token subject")
    try:
        user_id = UUID(sub)
    except ValueError as exc:
        raise unauthorized("Invalid token subject") from exc

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise unauthorized("User inactive or not found")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def get_membership(
    db: AsyncSession,
    user: User,
    organization_id: UUID,
) -> OrganizationMembership:
    if user.is_superuser:
        # Synthetic OWNER membership for superusers
        membership = OrganizationMembership(
            organization_id=organization_id,
            user_id=user.id,
            role=UserRole.OWNER,
        )
        return membership

    result = await db.execute(
        select(OrganizationMembership)
        .where(
            OrganizationMembership.organization_id == organization_id,
            OrganizationMembership.user_id == user.id,
        )
        .options(selectinload(OrganizationMembership.organization))
    )
    membership = result.scalar_one_or_none()
    if membership is None:
        raise forbidden("Not a member of this organization")
    return membership


def require_role(minimum: UserRole):
    """Dependency factory: require at least `minimum` role in X-Organization-Id."""

    async def _dep(
        db: DbSession,
        user: CurrentUser,
        x_organization_id: Annotated[UUID | None, Header(alias="X-Organization-Id")] = None,
    ) -> AuthContext:
        if x_organization_id is None:
            raise forbidden("X-Organization-Id header required")
        membership = await get_membership(db, user, x_organization_id)
        if not user.is_superuser:
            role = as_role(membership.role)
            if ROLE_RANK[role] < ROLE_RANK[minimum]:
                raise forbidden(f"Requires role {minimum.value} or higher")
        return AuthContext(user=user, membership=membership)

    return _dep


OrgOwner = Annotated[AuthContext, Depends(require_role(UserRole.OWNER))]
OrgAdmin = Annotated[AuthContext, Depends(require_role(UserRole.ADMIN))]
OrgMember = Annotated[AuthContext, Depends(require_role(UserRole.GUEST))]
