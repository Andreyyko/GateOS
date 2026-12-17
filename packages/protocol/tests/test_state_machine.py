"""Gate state machine contract tests."""

import pytest

from gateos_protocol.enums import CommandAction, GateState
from gateos_protocol.state_machine import (
    InvalidTransitionError,
    can_accept_command,
    can_transition,
    transition,
)


def test_normal_open_path() -> None:
    assert transition(GateState.CLOSED, GateState.OPENING) == GateState.OPENING
    assert transition(GateState.OPENING, GateState.OPEN) == GateState.OPEN


def test_normal_close_path() -> None:
    assert transition(GateState.OPEN, GateState.CLOSING) == GateState.CLOSING
    assert transition(GateState.CLOSING, GateState.CLOSED) == GateState.CLOSED


def test_stop_during_opening() -> None:
    assert can_transition(GateState.OPENING, GateState.STOPPED)
    assert can_accept_command(GateState.OPENING, CommandAction.STOP)


def test_stop_during_closing() -> None:
    assert can_transition(GateState.CLOSING, GateState.STOPPED)
    assert can_accept_command(GateState.CLOSING, CommandAction.STOP)


def test_fault_from_movement() -> None:
    assert can_transition(GateState.OPENING, GateState.FAULT)
    assert can_transition(GateState.CLOSING, GateState.FAULT)


def test_invalid_closed_to_open_direct() -> None:
    assert not can_transition(GateState.CLOSED, GateState.OPEN)
    with pytest.raises(InvalidTransitionError):
        transition(GateState.CLOSED, GateState.OPEN)


def test_idempotent_same_state() -> None:
    assert transition(GateState.CLOSED, GateState.CLOSED) == GateState.CLOSED


def test_open_not_accepted_while_opening() -> None:
    assert not can_accept_command(GateState.OPENING, CommandAction.OPEN)
    assert not can_accept_command(GateState.CLOSING, CommandAction.CLOSE)


def test_close_not_accepted_when_closed() -> None:
    assert not can_accept_command(GateState.CLOSED, CommandAction.CLOSE)


def test_stop_priority_states() -> None:
    for state in (GateState.OPENING, GateState.CLOSING, GateState.FAULT, GateState.UNKNOWN):
        assert can_accept_command(state, CommandAction.STOP)


def test_stopped_can_resume_either_direction() -> None:
    assert can_accept_command(GateState.STOPPED, CommandAction.OPEN)
    assert can_accept_command(GateState.STOPPED, CommandAction.CLOSE)


def test_inject_fault_always_allowed() -> None:
    assert can_accept_command(GateState.CLOSED, CommandAction.INJECT_FAULT)
    assert can_accept_command(GateState.OPENING, CommandAction.INJECT_FAULT)
