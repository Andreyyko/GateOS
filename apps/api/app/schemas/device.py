"""Device schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import ConnectionStatus, DeviceType, GateState
from app.schemas.common import ORMModel


class DeviceCreate(BaseModel):
    external_id: str = Field(min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9._:-]+$")
    name: str = Field(min_length=1, max_length=200)
    device_type: DeviceType = DeviceType.VIRTUAL
    firmware_version: str | None = Field(default=None, max_length=64)
    hardware_model: str | None = Field(default=None, max_length=128)
    capabilities: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    gate_id: UUID | None = Field(
        default=None,
        description="Optional gate to link immediately as primary",
    )


class DeviceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    firmware_version: str | None = None
    hardware_model: str | None = None
    capabilities: list[str] | None = None
    metadata: dict[str, Any] | None = None


class DeviceOut(ORMModel):
    id: UUID
    organization_id: UUID
    external_id: str
    name: str
    device_type: DeviceType
    firmware_version: str | None
    hardware_model: str | None
    connection_status: ConnectionStatus
    last_heartbeat_at: datetime | None
    last_communication_at: datetime | None
    ip_address: str | None
    reported_state: GateState
    capabilities: list[Any]
    last_error: str | None
    last_telemetry: dict[str, Any] | None
    metadata: dict[str, Any] = Field(validation_alias="metadata_json")
    created_at: datetime
    updated_at: datetime


class DeviceDiagnosticsOut(BaseModel):
    device: DeviceOut
    linked_gate_ids: list[UUID]
    heartbeat_stale: bool
    effective_ui_state: GateState
    notes: list[str]
