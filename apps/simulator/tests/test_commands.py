"""Simulator command handling without live MQTT broker."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock
from uuid import uuid4

from gateos_protocol.enums import CommandAction, CommandStatus, GateState
from gateos_protocol.messages import CommandMessage
from gateos_simulator.config import get_settings
from gateos_simulator.device import VirtualDevice


def _device() -> VirtualDevice:
    get_settings.cache_clear()
    d = VirtualDevice(get_settings())
    d._client = MagicMock()
    d._connected.set()
    d._publish = MagicMock()  # type: ignore[method-assign]
    return d


def test_open_completes_over_time() -> None:
    d = _device()
    d.hardware.open_duration_sec = 0.3
    cmd = CommandMessage(
        command_id=uuid4(),
        action=CommandAction.OPEN,
        issued_at=datetime.now(timezone.utc),
        expires_in=10,
    )
    d._handle_command(cmd)
    # Wait for movement thread
    import time

    deadline = time.time() + 3
    while time.time() < deadline and d.hardware.gate_state != GateState.OPEN:
        time.sleep(0.05)
    assert d.hardware.gate_state == GateState.OPEN
    assert d.hardware.position_pct == 100.0
    assert str(cmd.command_id) in d._recent_commands
    assert d._recent_commands[str(cmd.command_id)] == CommandStatus.COMPLETED


def test_duplicate_command_idempotent() -> None:
    d = _device()
    d.hardware.open_duration_sec = 0.2
    cmd_id = uuid4()
    cmd = CommandMessage(
        command_id=cmd_id,
        action=CommandAction.OPEN,
        issued_at=datetime.now(timezone.utc),
        expires_in=10,
    )
    d._handle_command(cmd)
    import time

    time.sleep(0.5)
    d._handle_command(cmd)  # duplicate
    # Should not crash; remembered status remains
    assert str(cmd_id) in d._recent_commands


def test_expired_command() -> None:
    d = _device()
    cmd = CommandMessage(
        command_id=uuid4(),
        action=CommandAction.OPEN,
        issued_at=datetime.now(timezone.utc) - timedelta(seconds=60),
        expires_in=5,
    )
    d._handle_command(cmd)
    assert d._recent_commands[str(cmd.command_id)] == CommandStatus.EXPIRED
    assert d.hardware.gate_state == GateState.CLOSED


def test_stop_during_open() -> None:
    d = _device()
    d.hardware.open_duration_sec = 2.0
    open_cmd = CommandMessage(
        command_id=uuid4(),
        action=CommandAction.OPEN,
        issued_at=datetime.now(timezone.utc),
        expires_in=10,
    )
    d._handle_command(open_cmd)
    import time

    time.sleep(0.3)
    stop_cmd = CommandMessage(
        command_id=uuid4(),
        action=CommandAction.STOP,
        issued_at=datetime.now(timezone.utc),
        expires_in=10,
    )
    d._handle_command(stop_cmd)
    time.sleep(0.2)
    assert d.hardware.gate_state == GateState.STOPPED
    assert d._recent_commands[str(stop_cmd.command_id)] == CommandStatus.COMPLETED
