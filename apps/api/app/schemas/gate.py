"""Gate schemas."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import GateState
from app.schemas.common import ORMModel


class GateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    device_id: UUID | None = Field(
        default=None,
        description="Optional existing device to link as primary controller",
    )


class GateUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    is_active: bool | None = None


class GateOut(ORMModel):
    id: UUID
    site_id: UUID
    name: str
    description: str | None
    reported_state: GateState
    position_pct: float | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    primary_device_id: UUID | None = None


class LinkDeviceRequest(BaseModel):
    device_id: UUID
    is_primary: bool = True
    role_label: str | None = Field(default=None, max_length=64)
