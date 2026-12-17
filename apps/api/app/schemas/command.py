"""Command and event schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import CommandAction, CommandStatus, GateState, Severity
from app.schemas.common import ORMModel


class GateCommandRequest(BaseModel):
    action: CommandAction
    expires_in: int = Field(default=10, ge=1, le=300)
    params: dict[str, Any] = Field(default_factory=dict)
    # Optional client-supplied id for idempotent retries
    command_id: UUID | None = None


class FaultInjectRequest(BaseModel):
    fault: str = Field(
        description="OBSTRUCTION | PHOTOELECTRIC | SENSOR_MALFUNCTION | MOTOR_JAM | POWER_LOSS"
    )
    expires_in: int = Field(default=10, ge=1, le=300)


class CommandOut(ORMModel):
    id: UUID
    organization_id: UUID
    gate_id: UUID | None
    device_id: UUID
    issued_by_user_id: UUID | None
    action: CommandAction
    status: CommandStatus
    issued_at: datetime
    expires_at: datetime
    accepted_at: datetime | None
    completed_at: datetime | None
    message: str | None
    params: dict[str, Any]
    gate_state_at_issue: GateState | None
    created_at: datetime
    updated_at: datetime


class DeviceEventOut(ORMModel):
    id: UUID
    organization_id: UUID
    device_id: UUID | None
    gate_id: UUID | None
    command_id: UUID | None
    event_type: str
    severity: Severity
    message: str | None
    gate_state: GateState | None
    payload: dict[str, Any]
    occurred_at: datetime
    created_at: datetime
