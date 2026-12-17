"""Automation CRUD — declarative rules only."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.models.automation import Automation, AutomationExecution
from app.models.user import User
from app.schemas.automation import (
    AutomationCreate,
    AutomationExecutionOut,
    AutomationOut,
    AutomationUpdate,
)
from app.schemas.common import Page, page_meta
from app.services.audit import write_audit


def _out(row: Automation) -> AutomationOut:
    return AutomationOut.model_validate(row)


async def create_automation(
    db: AsyncSession,
    *,
    org_id: UUID,
    actor: User,
    payload: AutomationCreate,
) -> AutomationOut:
    row = Automation(
        organization_id=org_id,
        name=payload.name.strip(),
        description=payload.description,
        enabled=payload.enabled,
        conditions=payload.conditions,
        actions=payload.actions,
    )
    db.add(row)
    await db.flush()
    await write_audit(
        db,
        action="automation.created",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="automation",
        resource_id=str(row.id),
        message=f"Created automation '{row.name}'",
    )
    await db.commit()
    await db.refresh(row)
    return _out(row)


async def list_automations(
    db: AsyncSession,
    *,
    org_id: UUID,
    page: int = 1,
    page_size: int = 50,
) -> Page[AutomationOut]:
    filters = [Automation.organization_id == org_id]
    total = await db.scalar(select(func.count()).select_from(Automation).where(*filters))
    result = await db.execute(
        select(Automation)
        .where(*filters)
        .order_by(Automation.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return Page(
        items=[_out(r) for r in result.scalars().all()],
        meta=page_meta(int(total or 0), page, page_size),
    )


async def get_automation(
    db: AsyncSession,
    *,
    org_id: UUID,
    automation_id: UUID,
) -> AutomationOut:
    row = await db.get(Automation, automation_id)
    if row is None or row.organization_id != org_id:
        raise not_found("Automation")
    return _out(row)


async def update_automation(
    db: AsyncSession,
    *,
    org_id: UUID,
    automation_id: UUID,
    actor: User,
    payload: AutomationUpdate,
) -> AutomationOut:
    row = await db.get(Automation, automation_id)
    if row is None or row.organization_id != org_id:
        raise not_found("Automation")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(row, key, value)
    await write_audit(
        db,
        action="automation.updated",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="automation",
        resource_id=str(row.id),
        message=f"Updated automation '{row.name}'",
        metadata=data,
    )
    await db.commit()
    await db.refresh(row)
    return _out(row)


async def delete_automation(
    db: AsyncSession,
    *,
    org_id: UUID,
    automation_id: UUID,
    actor: User,
) -> None:
    row = await db.get(Automation, automation_id)
    if row is None or row.organization_id != org_id:
        raise not_found("Automation")
    await write_audit(
        db,
        action="automation.deleted",
        actor_user_id=actor.id,
        organization_id=org_id,
        resource_type="automation",
        resource_id=str(row.id),
        message=f"Deleted automation '{row.name}'",
    )
    await db.delete(row)
    await db.commit()


async def list_executions(
    db: AsyncSession,
    *,
    org_id: UUID,
    automation_id: UUID | None = None,
    page: int = 1,
    page_size: int = 50,
) -> Page[AutomationExecutionOut]:
    query = (
        select(AutomationExecution)
        .join(Automation, AutomationExecution.automation_id == Automation.id)
        .where(Automation.organization_id == org_id)
    )
    count_query = (
        select(func.count())
        .select_from(AutomationExecution)
        .join(Automation, AutomationExecution.automation_id == Automation.id)
        .where(Automation.organization_id == org_id)
    )
    if automation_id is not None:
        query = query.where(AutomationExecution.automation_id == automation_id)
        count_query = count_query.where(AutomationExecution.automation_id == automation_id)
    total = await db.scalar(count_query)
    result = await db.execute(
        query.order_by(AutomationExecution.executed_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    items = [AutomationExecutionOut.model_validate(e) for e in result.scalars().all()]
    return Page(items=items, meta=page_meta(int(total or 0), page, page_size))
