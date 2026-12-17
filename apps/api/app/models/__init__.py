"""ORM models — import all so Alembic and metadata see them."""

from app.models.access import AccessAttempt, AccessCode
from app.models.audit import AuditLog
from app.models.automation import Automation, AutomationExecution
from app.models.command import Command, DeviceEvent
from app.models.device import Device, Sensor
from app.models.enums import (
    CommandAction,
    CommandStatus,
    ConnectionStatus,
    DeviceType,
    GateState,
    Severity,
    UserRole,
)
from app.models.gate import Gate, GateDevice
from app.models.organization import Organization, Site
from app.models.user import OrganizationMembership, User

__all__ = [
    "AccessAttempt",
    "AccessCode",
    "AuditLog",
    "Automation",
    "AutomationExecution",
    "Command",
    "CommandAction",
    "CommandStatus",
    "ConnectionStatus",
    "Device",
    "DeviceEvent",
    "DeviceType",
    "Gate",
    "GateDevice",
    "GateState",
    "Organization",
    "OrganizationMembership",
    "Sensor",
    "Severity",
    "Site",
    "User",
    "UserRole",
]
