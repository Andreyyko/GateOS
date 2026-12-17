"""Virtual GPIO / gate hardware state for the simulator."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field

from gateos_protocol.enums import GateState
from gateos_protocol.messages import SensorSignals


@dataclass
class VirtualHardware:
    """Independent of backend — mirrors what an ESP32 would track locally."""

    gate_state: GateState = GateState.CLOSED
    position_pct: float = 0.0  # 0 closed, 100 open
    movement_progress_pct: float | None = None
    power_ok: bool = True
    motor_relay: bool = False
    direction_open: bool = False
    direction_close: bool = False
    obstruction: bool = False
    photoelectric: bool = False
    manual_button: bool = False
    sensor_malfunction: bool = False
    motor_jam: bool = False
    open_duration_sec: float = 5.0
    close_duration_sec: float = 5.0
    started_at: float = field(default_factory=time.monotonic)
    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def uptime_sec(self) -> float:
        return time.monotonic() - self.started_at

    def sensor_signals(self) -> SensorSignals:
        with self._lock:
            # Limit switches derived from position (unless malfunction)
            if self.sensor_malfunction:
                limit_open = False
                limit_closed = False
            else:
                limit_open = self.position_pct >= 99.5
                limit_closed = self.position_pct <= 0.5
            return SensorSignals(
                limit_open=limit_open,
                limit_closed=limit_closed,
                photoelectric=self.photoelectric,
                obstruction=self.obstruction,
                manual_button=self.manual_button,
                power_ok=self.power_ok,
                motor_relay=self.motor_relay,
                direction_open=self.direction_open,
                direction_close=self.direction_close,
            )

    def snapshot(self) -> dict:
        with self._lock:
            return {
                "gate_state": self.gate_state.value,
                "position_pct": self.position_pct,
                "movement_progress_pct": self.movement_progress_pct,
                "sensors": self.sensor_signals().model_dump(),
                "uptime_sec": self.uptime_sec(),
            }

    def set_power(self, ok: bool) -> None:
        with self._lock:
            self.power_ok = ok
            if not ok:
                self.motor_relay = False
                self.direction_open = False
                self.direction_close = False
                if self.gate_state in {GateState.OPENING, GateState.CLOSING}:
                    self.gate_state = GateState.STOPPED
                    self.movement_progress_pct = None

    def inject_obstruction(self, active: bool = True) -> None:
        with self._lock:
            self.obstruction = active

    def inject_photoelectric(self, active: bool = True) -> None:
        with self._lock:
            self.photoelectric = active

    def inject_sensor_malfunction(self, active: bool = True) -> None:
        with self._lock:
            self.sensor_malfunction = active

    def inject_motor_jam(self, active: bool = True) -> None:
        with self._lock:
            self.motor_jam = active
            if active and self.gate_state in {GateState.OPENING, GateState.CLOSING}:
                self.gate_state = GateState.FAULT
                self.motor_relay = False
                self.direction_open = False
                self.direction_close = False
                self.movement_progress_pct = None

    def begin_opening(self) -> None:
        with self._lock:
            self.gate_state = GateState.OPENING
            self.direction_open = True
            self.direction_close = False
            self.motor_relay = True
            self.movement_progress_pct = 0.0

    def begin_closing(self) -> None:
        with self._lock:
            self.gate_state = GateState.CLOSING
            self.direction_open = False
            self.direction_close = True
            self.motor_relay = True
            self.movement_progress_pct = 0.0

    def apply_stop(self) -> None:
        with self._lock:
            if self.gate_state in {GateState.OPENING, GateState.CLOSING}:
                self.gate_state = GateState.STOPPED
            self.motor_relay = False
            self.direction_open = False
            self.direction_close = False
            self.movement_progress_pct = None

    def update_position(self, position_pct: float, progress_pct: float) -> None:
        with self._lock:
            self.position_pct = position_pct
            self.movement_progress_pct = progress_pct

    def complete_open(self) -> None:
        with self._lock:
            self.position_pct = 100.0
            self.gate_state = GateState.OPEN
            self.motor_relay = False
            self.direction_open = False
            self.direction_close = False
            self.movement_progress_pct = None

    def complete_close(self) -> None:
        with self._lock:
            self.position_pct = 0.0
            self.gate_state = GateState.CLOSED
            self.motor_relay = False
            self.direction_open = False
            self.direction_close = False
            self.movement_progress_pct = None

    def fail_movement(self, *, fault: bool) -> None:
        with self._lock:
            self.gate_state = GateState.FAULT if fault else GateState.STOPPED
            self.motor_relay = False
            self.direction_open = False
            self.direction_close = False
            self.movement_progress_pct = None

    def clear_fault_to_stopped(self) -> None:
        with self._lock:
            self.gate_state = GateState.STOPPED
            self.motor_jam = False
