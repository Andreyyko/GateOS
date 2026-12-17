"""Gate and gate↔device association."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.enums import GateState

if TYPE_CHECKING:
    from app.models.device import Device, Sensor
    from app.models.organization import Site


class Gate(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    __tablename__ = "gates"

    site_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("sites.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Last known reported state from a linked device (not assumed when offline)
    reported_state: Mapped[GateState] = mapped_column(
        String(20), default=GateState.UNKNOWN, nullable=False
    )
    position_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    site: Mapped[Site] = relationship(back_populates="gates")
    device_links: Mapped[list[GateDevice]] = relationship(
        back_populates="gate",
        cascade="all, delete-orphan",
    )
    sensors: Mapped[list[Sensor]] = relationship(back_populates="gate")


class GateDevice(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Many-to-many: a device may control multiple gates; a gate may have multiple devices later."""

    __tablename__ = "gate_devices"
    __table_args__ = (
        UniqueConstraint("gate_id", "device_id", name="uq_gate_device"),
    )

    gate_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("gates.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("devices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    role_label: Mapped[str | None] = mapped_column(String(64), nullable=True)

    gate: Mapped[Gate] = relationship(back_populates="device_links")
    device: Mapped[Device] = relationship(back_populates="gate_links")
