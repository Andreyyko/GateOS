"""Declarative automation schemas — allowlisted conditions/actions only."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel

ALLOWED_CONDITION_TYPES = {
    "gate_state",
    "open_duration_sec",
    "device_connection",
    "sensor",
    "sensors_clear_for_close",
}
ALLOWED_ACTION_TYPES = {"issue_command", "record_event"}
ALLOWED_COMMAND_ACTIONS = {"OPEN", "CLOSE", "STOP"}


class AutomationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    enabled: bool = True
    conditions: dict[str, Any] = Field(default_factory=dict)
    actions: list[dict[str, Any]] = Field(default_factory=list, min_length=1)

    @field_validator("conditions")
    @classmethod
    def validate_conditions(cls, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_conditions(value)

    @field_validator("actions")
    @classmethod
    def validate_actions(cls, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return _validate_actions(value)


class AutomationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    enabled: bool | None = None
    conditions: dict[str, Any] | None = None
    actions: list[dict[str, Any]] | None = None

    @field_validator("conditions")
    @classmethod
    def validate_conditions(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is None:
            return None
        return _validate_conditions(value)

    @field_validator("actions")
    @classmethod
    def validate_actions(
        cls, value: list[dict[str, Any]] | None
    ) -> list[dict[str, Any]] | None:
        if value is None:
            return None
        return _validate_actions(value)


class AutomationOut(ORMModel):
    id: UUID
    organization_id: UUID
    name: str
    description: str | None
    enabled: bool
    conditions: dict[str, Any]
    actions: list[Any]
    created_at: datetime
    updated_at: datetime


class AutomationExecutionOut(ORMModel):
    id: UUID
    automation_id: UUID
    success: bool
    error_message: str | None
    trigger_event: str | None
    context: dict[str, Any]
    executed_at: datetime
    created_at: datetime


def _validate_conditions(value: dict[str, Any]) -> dict[str, Any]:
    clauses = value.get("all")
    if not isinstance(clauses, list) or not clauses:
        raise ValueError("conditions.all must be a non-empty list")
    for clause in clauses:
        if not isinstance(clause, dict):
            raise ValueError("Each condition must be an object")
        ctype = clause.get("type")
        if ctype not in ALLOWED_CONDITION_TYPES:
            raise ValueError(f"Unsupported condition type: {ctype}")
        if ctype == "gate_state" and "equals" not in clause:
            raise ValueError("gate_state requires equals")
        if ctype == "open_duration_sec" and "gte" not in clause:
            raise ValueError("open_duration_sec requires gte")
        if ctype == "device_connection" and "equals" not in clause:
            raise ValueError("device_connection requires equals")
        if ctype == "sensor" and (
            "key" not in clause or "equals" not in clause
        ):
            raise ValueError("sensor requires key and equals")
    return value


def _validate_actions(value: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not value:
        raise ValueError("actions must be non-empty")
    for action in value:
        if not isinstance(action, dict):
            raise ValueError("Each action must be an object")
        atype = action.get("type")
        if atype not in ALLOWED_ACTION_TYPES:
            raise ValueError(f"Unsupported action type: {atype}")
        if atype == "issue_command":
            cmd = action.get("action")
            if cmd not in ALLOWED_COMMAND_ACTIONS:
                raise ValueError(f"Unsupported command action: {cmd}")
            if not action.get("gate_id"):
                raise ValueError("issue_command requires gate_id")
        if atype == "record_event" and not action.get("event_type"):
            raise ValueError("record_event requires event_type")
    return value
