"""Virtual hardware unit tests."""

from gateos_protocol.enums import GateState
from gateos_simulator.hardware import VirtualHardware


def test_initial_closed() -> None:
    hw = VirtualHardware()
    assert hw.gate_state == GateState.CLOSED
    assert hw.position_pct == 0.0
    signals = hw.sensor_signals()
    assert signals.limit_closed is True
    assert signals.limit_open is False
    assert signals.power_ok is True


def test_opening_and_complete() -> None:
    hw = VirtualHardware()
    hw.begin_opening()
    assert hw.gate_state == GateState.OPENING
    assert hw.motor_relay is True
    hw.complete_open()
    assert hw.gate_state == GateState.OPEN
    assert hw.position_pct == 100.0
    assert hw.sensor_signals().limit_open is True


def test_power_loss_stops_motion() -> None:
    hw = VirtualHardware()
    hw.begin_closing()
    hw.set_power(False)
    assert hw.power_ok is False
    assert hw.gate_state == GateState.STOPPED
    assert hw.motor_relay is False
