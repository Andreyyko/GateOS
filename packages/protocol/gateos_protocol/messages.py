"""Pydantic MQTT message schemas shared by API and simulator."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from gateos_protocol.enums import (
    CommandAction,
    CommandStatus,
    ConnectionStatus,
    GateState,
    Severity,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CommandMessage(BaseModel):
    """Published by backend on .../commands. QoS 1. Never retained."""

    command_id: UUID
    action: CommandAction
    issued_at: datetime
    expires_in: int = Field(default=10, ge=1, le=300, description="Seconds until expiry")
    params: dict[str, Any] = Field(default_factory=dict)
    correlation_id: str | None = None

    @field_validator("issued_at")
    @classmethod
    def ensure_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class CommandAckMessage(BaseModel):
    """Device acknowledgement. Receipt ≠ movement complete."""

    command_id: UUID
    device_id: str
    status: CommandStatus
    message: str | None = None
    timestamp: datetime = Field(default_factory=utc_now)
    gate_state: GateState | None = None


class SensorSignals(BaseModel):
    """Virtual / physical sensor GPIO snapshot."""

    limit_open: bool = False
    limit_closed: bool = False
    photoelectric: bool = False
    obstruction: bool = False
    manual_button: bool = False
    power_ok: bool = True
    motor_relay: bool = False
    direction_open: bool = False
    direction_close: bool = False


class TelemetryMessage(BaseModel):
    """Periodic / event-driven telemetry from device."""

    device_id: str
    timestamp: datetime = Field(default_factory=utc_now)
    gate_state: GateState
    position_pct: float = Field(ge=0.0, le=100.0, description="0=closed, 100=open")
    movement_progress_pct: float | None = Field(
        default=None, ge=0.0, le=100.0, description="Progress of current move"
    )
    sensors: SensorSignals = Field(default_factory=SensorSignals)
    firmware_version: str | None = None
    uptime_sec: float | None = None
    rssi: int | None = None
    extras: dict[str, Any] = Field(default_factory=dict)


class DeviceStatusMessage(BaseModel):
    """Connection / identity heartbeat. LWT publishes OFFLINE on unclean disconnect."""

    device_id: str
    connection: ConnectionStatus
    timestamp: datetime = Field(default_factory=utc_now)
    firmware_version: str | None = None
    hardware_model: str | None = None
    ip_address: str | None = None
    last_error: str | None = None
    capabilities: list[str] = Field(default_factory=list)


class DeviceEventMessage(BaseModel):
    """Discrete device events (faults, sensor trips, restarts, etc.)."""

    event_id: UUID
    device_id: str
    event_type: str
    severity: Severity = Severity.INFO
    timestamp: datetime = Field(default_factory=utc_now)
    gate_state: GateState | None = None
    message: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    command_id: UUID | None = None
