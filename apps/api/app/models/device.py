"""Device registry and sensor models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import ConnectionStatus, DeviceType, GateState

if TYPE_CHECKING:
    from app.models.gate import Gate, GateDevice
    from app.models.organization import Organization


class Device(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """IoT controller (simulator or physical). Not forced 1:1 with a gate."""

    __tablename__ = "devices"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # External / MQTT device identity (stable across restarts)
    external_id: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    device_type: Mapped[DeviceType] = mapped_column(
        String(40), default=DeviceType.VIRTUAL, nullable=False
    )
    firmware_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    hardware_model: Mapped[str | None] = mapped_column(String(128), nullable=True)
    connection_status: Mapped[ConnectionStatus] = mapped_column(
        String(20), default=ConnectionStatus.UNKNOWN, nullable=False
    )
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_communication_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reported_state: Mapped[GateState] = mapped_column(
        String(20), default=GateState.UNKNOWN, nullable=False
    )
    capabilities: Mapped[list[Any]] = mapped_column(JSONB, default=list, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_telemetry: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(
        "metadata", JSONB, default=dict, nullable=False
    )

    organization: Mapped[Organization] = relationship()
    gate_links: Mapped[list[GateDevice]] = relationship(
        back_populates="device",
        cascade="all, delete-orphan",
    )
    sensors: Mapped[list[Sensor]] = relationship(
        back_populates="device",
        cascade="all, delete-orphan",
    )


class Sensor(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "sensors"

    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    gate_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("gates.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    sensor_key: Mapped[str] = mapped_column(String(64), nullable=False)
    gpio_label: Mapped[str | None] = mapped_column(String(64), nullable=True)
    value_bool: Mapped[bool | None] = mapped_column(nullable=True)
    value_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    is_faulty: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    device: Mapped[Device] = relationship(back_populates="sensors")
    gate: Mapped[Gate | None] = relationship(back_populates="sensors")
