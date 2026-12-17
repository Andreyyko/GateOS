"""Gate state machine: allowed transitions (shared contract).

Backend and simulator must agree on these transitions. Invalid transitions
must be rejected.
"""

from __future__ import annotations

from gateos_protocol.enums import CommandAction, GateState

# Explicit allowed transitions: from_state -> frozenset of to_states
ALLOWED_TRANSITIONS: dict[GateState, frozenset[GateState]] = {
    GateState.CLOSED: frozenset({GateState.OPENING, GateState.FAULT, GateState.UNKNOWN}),
    GateState.OPENING: frozenset(
        {GateState.OPEN, GateState.STOPPED, GateState.FAULT, GateState.UNKNOWN}
    ),
    GateState.OPEN: frozenset({GateState.CLOSING, GateState.FAULT, GateState.UNKNOWN}),
    GateState.CLOSING: frozenset(
        {GateState.CLOSED, GateState.STOPPED, GateState.FAULT, GateState.UNKNOWN}
    ),
    GateState.STOPPED: frozenset(
        {
            GateState.OPENING,
            GateState.CLOSING,
            GateState.FAULT,
            GateState.UNKNOWN,
        }
    ),
    GateState.FAULT: frozenset(
        {
            GateState.STOPPED,  # after reset / clear
            GateState.UNKNOWN,
            GateState.CLOSED,  # careful recovery after verified safe
            GateState.OPEN,
        }
    ),
    GateState.UNKNOWN: frozenset(set(GateState)),  # recovery can go anywhere once known
}

# Commands that are valid in a given state (device may still reject for other reasons)
COMMANDS_ALLOWED_IN_STATE: dict[GateState, frozenset[CommandAction]] = {
    GateState.CLOSED: frozenset({CommandAction.OPEN, CommandAction.RESET_FAULT}),
    GateState.OPENING: frozenset({CommandAction.STOP}),
    GateState.OPEN: frozenset({CommandAction.CLOSE, CommandAction.RESET_FAULT}),
    GateState.CLOSING: frozenset({CommandAction.STOP}),
    GateState.STOPPED: frozenset(
        {CommandAction.OPEN, CommandAction.CLOSE, CommandAction.RESET_FAULT}
    ),
    GateState.FAULT: frozenset({CommandAction.RESET_FAULT, CommandAction.STOP}),
    GateState.UNKNOWN: frozenset({CommandAction.STOP, CommandAction.RESET_FAULT}),
}


class InvalidTransitionError(ValueError):
    """Raised when a state transition is not allowed."""


def can_transition(from_state: GateState, to_state: GateState) -> bool:
    if from_state == to_state:
        return True  # idempotent / no-op
    return to_state in ALLOWED_TRANSITIONS.get(from_state, frozenset())


def transition(from_state: GateState, to_state: GateState) -> GateState:
    if not can_transition(from_state, to_state):
        raise InvalidTransitionError(
            f"Invalid gate transition: {from_state.value} -> {to_state.value}"
        )
    return to_state


def can_accept_command(state: GateState, action: CommandAction) -> bool:
    if action == CommandAction.INJECT_FAULT:
        return True  # simulator / diagnostic path
    if action == CommandAction.STOP:
        # STOP always accepted for safety when moving or unknown
        return state in {
            GateState.OPENING,
            GateState.CLOSING,
            GateState.STOPPED,
            GateState.FAULT,
            GateState.UNKNOWN,
        }
    return action in COMMANDS_ALLOWED_IN_STATE.get(state, frozenset())
