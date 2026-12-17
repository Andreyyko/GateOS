"""Domain enums stored in PostgreSQL as strings."""

from enum import Enum


class UserRole(str, Enum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    GUEST = "GUEST"


class ConnectionStatus(str, Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    UNKNOWN = "UNKNOWN"


class GateState(str, Enum):
    CLOSED = "CLOSED"
    OPENING = "OPENING"
    OPEN = "OPEN"
    CLOSING = "CLOSING"
    STOPPED = "STOPPED"
    FAULT = "FAULT"
    UNKNOWN = "UNKNOWN"


class CommandAction(str, Enum):
    OPEN = "OPEN"
    CLOSE = "CLOSE"
    STOP = "STOP"
    RESET_FAULT = "RESET_FAULT"
    INJECT_FAULT = "INJECT_FAULT"


class CommandStatus(str, Enum):
    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class Severity(str, Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class DeviceType(str, Enum):
    VIRTUAL = "VIRTUAL"
    ESP32_S3 = "ESP32_S3"
    OTHER = "OTHER"


# Role hierarchy for authorization checks
ROLE_RANK = {
    UserRole.GUEST: 1,
    UserRole.ADMIN: 2,
    UserRole.OWNER: 3,
}
