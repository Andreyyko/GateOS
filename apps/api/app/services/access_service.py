"""Access PIN lifecycle — create, revoke, redeem with lockout and audit."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.core.security import hash_pin, verify_pin
from app.models.access import AccessAttempt, AccessCode
from app.models.enums import CommandAction, UserRole
from app.models.user import User
from app.schemas.access import (
    AccessAttemptOut,
    AccessCodeCreate,
    AccessCodeCreated,
    AccessCodeOut,
    AccessRedeemRequest,
    AccessRedeemResponse,
)
from app.schemas.command import GateCommandRequest
from app.schemas.common import Page, page_meta
from app.services import command_service
from app.services.audit import write_audit
from app.services.gate_service import get_gate_for_org
from app.services.org_service import get_site_for_org

logger = logging.getLogger("gateos.access")

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def _code_out(code: AccessCode) -> AccessCodeOut:
    return AccessCodeOut.model_validate(code)


async def create_access_code(
    db: AsyncSession,
    *,
    org_id: UUID,
    actor: User,
    payload: AccessCodeCreate,
) -> AccessCodeCreated:
    if payload.site_id is not None:
        await get_site_for_org(db, org_id, payload.site_id)
    if payload.gate_id is not None:
        await get_gate_for_org(db, org_id, payload.gate_id)

    max_uses = 1 if payload.one_time else payload.max_uses
    code = AccessCode(
        organization_id=org_id,
        site_id=payload.site_id,
        gate_id=payload.gate_id,
        created_by_user_id=actor.id,
        label=payload.label.strip(),
        pin_hash=hash_pin(payload.pin),
        expires_at=payload.expires_at,
        max_uses=max_uses,
        one_time=payload.one_time,
        restrictions={"issue_open_on_redeem": payload.issue_open_on_redeem},
    )
    db.add(code)
    await db.flush()
    await write_audit(
        db,
        action="access_code.created",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="access_code",
        resource_id=str(code.id),
        message=f"Created access code '{code.label}'",
        metadata={
            "one_time": code.one_time,
            "max_uses": code.max_uses,
            "gate_id": str(code.gate_id) if code.gate_id else None,
        },
    )
    await db.commit()
    await db.refresh(code)
    return AccessCodeCreated(code=_code_out(code), pin=payload.pin)


async def list_access_codes(
    db: AsyncSession,
    *,
    org_id: UUID,
    include_revoked: bool = False,
    page: int = 1,
    page_size: int = 50,
) -> Page[AccessCodeOut]:
    filters = [AccessCode.organization_id == org_id]
    if not include_revoked:
        filters.append(AccessCode.is_revoked.is_(False))
    total = await db.scalar(select(func.count()).select_from(AccessCode).where(*filters))
    result = await db.execute(
        select(AccessCode)
        .where(*filters)
        .order_by(AccessCode.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [_code_out(c) for c in result.scalars().all()]
    return Page(items=items, meta=page_meta(int(total or 0), page, page_size))


async def revoke_access_code(
    db: AsyncSession,
    *,
    org_id: UUID,
    code_id: UUID,
    actor: User,
) -> AccessCodeOut:
    code = await db.get(AccessCode, code_id)
    if code is None or code.organization_id != org_id:
        raise not_found("Access code")
    if code.is_revoked:
        return _code_out(code)
    now = datetime.now(timezone.utc)
    code.is_revoked = True
    code.revoked_at = now
    await write_audit(
        db,
        action="access_code.revoked",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="access_code",
        resource_id=str(code.id),
        message=f"Revoked access code '{code.label}'",
    )
    await db.commit()
    await db.refresh(code)
    return _code_out(code)


async def list_access_attempts(
    db: AsyncSession,
    *,
    org_id: UUID,
    access_code_id: UUID | None = None,
    page: int = 1,
    page_size: int = 50,
) -> Page[AccessAttemptOut]:
    filters = [AccessAttempt.organization_id == org_id]
    if access_code_id is not None:
        filters.append(AccessAttempt.access_code_id == access_code_id)
    total = await db.scalar(select(func.count()).select_from(AccessAttempt).where(*filters))
    result = await db.execute(
        select(AccessAttempt)
        .where(*filters)
        .order_by(AccessAttempt.attempted_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [AccessAttemptOut.model_validate(a) for a in result.scalars().all()]
    return Page(items=items, meta=page_meta(int(total or 0), page, page_size))


async def _record_attempt(
    db: AsyncSession,
    *,
    org_id: UUID,
    code: AccessCode | None,
    gate_id: UUID | None,
    success: bool,
    reason: str,
    ip_address: str | None,
) -> None:
    db.add(
        AccessAttempt(
            access_code_id=code.id if code else None,
            organization_id=org_id,
            gate_id=gate_id or (code.gate_id if code else None),
            success=success,
            reason=reason,
            ip_address=ip_address,
            attempted_at=datetime.now(timezone.utc),
        )
    )


async def redeem_access_code(
    db: AsyncSession,
    *,
    org_id: UUID,
    actor: User,
    actor_role: UserRole,
    payload: AccessRedeemRequest,
    ip_address: str | None = None,
) -> AccessRedeemResponse:
    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(AccessCode).where(
            AccessCode.organization_id == org_id,
            AccessCode.is_revoked.is_(False),
        )
    )
    codes = list(result.scalars().all())
    matched: AccessCode | None = None
    for code in codes:
        if verify_pin(payload.pin, code.pin_hash):
            matched = code
            break

    if matched is None:
        await _record_attempt(
            db,
            org_id=org_id,
            code=None,
            gate_id=payload.gate_id,
            success=False,
            reason="invalid_pin",
            ip_address=ip_address,
        )
        await db.commit()
        return AccessRedeemResponse(success=False, reason="Invalid PIN")

    if matched.locked_until and matched.locked_until > now:
        await _record_attempt(
            db,
            org_id=org_id,
            code=matched,
            gate_id=payload.gate_id,
            success=False,
            reason="locked",
            ip_address=ip_address,
        )
        await db.commit()
        return AccessRedeemResponse(
            success=False,
            reason="Access code temporarily locked",
            access_code_id=matched.id,
        )

    if matched.expires_at and matched.expires_at <= now:
        await _record_attempt(
            db,
            org_id=org_id,
            code=matched,
            gate_id=payload.gate_id,
            success=False,
            reason="expired",
            ip_address=ip_address,
        )
        await db.commit()
        return AccessRedeemResponse(
            success=False, reason="Access code expired", access_code_id=matched.id
        )

    if matched.max_uses is not None and matched.use_count >= matched.max_uses:
        await _record_attempt(
            db,
            org_id=org_id,
            code=matched,
            gate_id=payload.gate_id,
            success=False,
            reason="max_uses",
            ip_address=ip_address,
        )
        await db.commit()
        return AccessRedeemResponse(
            success=False, reason="Access code use limit reached", access_code_id=matched.id
        )

    target_gate = payload.gate_id or matched.gate_id
    if matched.gate_id is not None and payload.gate_id is not None:
        if matched.gate_id != payload.gate_id:
            matched.failed_attempts += 1
            if matched.failed_attempts >= MAX_FAILED_ATTEMPTS:
                matched.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            await _record_attempt(
                db,
                org_id=org_id,
                code=matched,
                gate_id=payload.gate_id,
                success=False,
                reason="wrong_gate",
                ip_address=ip_address,
            )
            await db.commit()
            return AccessRedeemResponse(
                success=False,
                reason="PIN not valid for this gate",
                access_code_id=matched.id,
            )

    if target_gate is None:
        await _record_attempt(
            db,
            org_id=org_id,
            code=matched,
            gate_id=None,
            success=False,
            reason="gate_required",
            ip_address=ip_address,
        )
        await db.commit()
        return AccessRedeemResponse(
            success=False,
            reason="gate_id required for this access code",
            access_code_id=matched.id,
        )

    # Scope check: gate must belong to org
    await get_gate_for_org(db, org_id, target_gate)

    matched.failed_attempts = 0
    matched.locked_until = None
    matched.use_count += 1
    if matched.one_time or (
        matched.max_uses is not None and matched.use_count >= matched.max_uses
    ):
        matched.is_revoked = True
        matched.revoked_at = now

    await _record_attempt(
        db,
        org_id=org_id,
        code=matched,
        gate_id=target_gate,
        success=True,
        reason="ok",
        ip_address=ip_address,
    )
    await write_audit(
        db,
        action="access_code.redeemed",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="access_code",
        resource_id=str(matched.id),
        message=f"Redeemed access code '{matched.label}'",
        metadata={"gate_id": str(target_gate)},
        ip_address=ip_address,
    )
    await db.commit()

    command_id = None
    issue_open = bool((matched.restrictions or {}).get("issue_open_on_redeem", True))
    if issue_open:
        try:
            cmd = await command_service.issue_gate_command(
                db,
                org_id=org_id,
                gate_id=target_gate,
                actor=actor,
                actor_role=actor_role,
                payload=GateCommandRequest(action=CommandAction.OPEN, expires_in=30),
                source="access",
            )
            command_id = cmd.id
        except Exception as exc:
            logger.warning("Access redeem OK but OPEN failed: %s", exc)
            return AccessRedeemResponse(
                success=True,
                reason=f"PIN accepted; OPEN failed: {exc}",
                access_code_id=matched.id,
            )

    # Notify automation engine (best-effort)
    try:
        from app.services.automation_engine import on_access_redeemed

        await on_access_redeemed(org_id=org_id, gate_id=target_gate, access_code_id=matched.id)
    except Exception:
        logger.exception("Automation hook after access redeem failed")

    return AccessRedeemResponse(
        success=True,
        reason="ok",
        access_code_id=matched.id,
        command_id=command_id,
    )
