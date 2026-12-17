"""Shared enumerations for GateOS MQTT and domain contracts."""

from enum import Enum


class GateState(str, Enum):
    """Canonical gate state machine states."""

    CLOSED = "CLOSED"
    OPENING = "OPENING"
    OPEN = "OPEN"
    CLOSING = "CLOSING"
    STOPPED = "STOPPED"
    FAULT = "FAULT"
    UNKNOWN = "UNKNOWN"


class CommandAction(str, Enum):
    """Device command actions."""

    OPEN = "OPEN"
    CLOSE = "CLOSE"
    STOP = "STOP"
    RESET_FAULT = "RESET_FAULT"
    # Dev / simulator only — never sent to real firmware without explicit support
    INJECT_FAULT = "INJECT_FAULT"


class CommandStatus(str, Enum):
    """Lifecycle of a command. ACK ≠ COMPLETED."""

    PENDING = "PENDING"
    ACCEPTED = "ACCEPTED"
    EXECUTING = "EXECUTING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class ConnectionStatus(str, Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    UNKNOWN = "UNKNOWN"


class Severity(str, Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class MessageType(str, Enum):
    COMMAND = "command"
    ACK = "ack"
    TELEMETRY = "telemetry"
    STATUS = "status"
    EVENT = "event"
