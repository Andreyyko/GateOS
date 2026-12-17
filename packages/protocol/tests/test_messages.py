from datetime import datetime, timezone
from uuid import uuid4

from gateos_protocol.enums import CommandAction, GateState
from gateos_protocol.messages import CommandMessage, TelemetryMessage


def test_command_message_roundtrip() -> None:
    msg = CommandMessage(
        command_id=uuid4(),
        action=CommandAction.OPEN,
        issued_at=datetime.now(timezone.utc),
        expires_in=10,
    )
    data = msg.model_dump(mode="json")
    restored = CommandMessage.model_validate(data)
    assert restored.action == CommandAction.OPEN


def test_telemetry_position_bounds() -> None:
    tel = TelemetryMessage(
        device_id="sim-1",
        gate_state=GateState.OPENING,
        position_pct=42.5,
    )
    assert tel.position_pct == 42.5
