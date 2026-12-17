"""Virtual IoT controller: MQTT heartbeat, telemetry, LWT, command listener."""

from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from collections import OrderedDict
from datetime import datetime, timezone
from typing import Any

import paho.mqtt.client as mqtt
from pydantic import ValidationError

from gateos_protocol.enums import CommandAction, CommandStatus, ConnectionStatus, GateState, Severity
from gateos_protocol.messages import (
    CommandAckMessage,
    CommandMessage,
    DeviceEventMessage,
    DeviceStatusMessage,
    TelemetryMessage,
)
from gateos_protocol.state_machine import can_accept_command, can_transition
from gateos_protocol.topics import TopicBuilder
from gateos_simulator.config import SimulatorSettings
from gateos_simulator.hardware import VirtualHardware

logger = logging.getLogger("gateos.simulator.device")

CAPABILITIES = [
    "OPEN",
    "CLOSE",
    "STOP",
    "RESET_FAULT",
    "TELEMETRY",
    "FAULT_INJECT",
]


class VirtualDevice:
    def __init__(self, settings: SimulatorSettings) -> None:
        self.settings = settings
        self.device_id = settings.simulator_device_id
        self.topics = TopicBuilder(settings.mqtt_topic_prefix)
        self.hardware = VirtualHardware(
            open_duration_sec=settings.simulator_open_duration_sec,
            close_duration_sec=settings.simulator_close_duration_sec,
        )
        self._client: mqtt.Client | None = None
        self._connected = threading.Event()
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        self._recent_commands: OrderedDict[str, CommandStatus] = OrderedDict()
        self._command_lock = threading.Lock()
        self._move_stop = threading.Event()
        self._move_thread: threading.Thread | None = None
        self._move_lock = threading.Lock()
        self._active_move_command_id: uuid.UUID | None = None

    @property
    def mqtt_connected(self) -> bool:
        return self._connected.is_set()

    def start(self) -> None:
        client_id = f"gateos-sim-{self.device_id}"
        self._client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
            protocol=mqtt.MQTTv311,
            clean_session=True,
        )
        self._client.username_pw_set(
            self.settings.mqtt_simulator_username,
            self.settings.mqtt_simulator_password,
        )
        if self.settings.mqtt_tls:
            import ssl

            self._client.tls_set(
                ca_certs=self.settings.mqtt_tls_ca_certs,
                tls_version=ssl.PROTOCOL_TLS_CLIENT,
            )
            if self.settings.mqtt_tls_insecure:
                self._client.tls_insecure_set(True)
        lwt = DeviceStatusMessage(
            device_id=self.device_id,
            connection=ConnectionStatus.OFFLINE,
            firmware_version=self.settings.firmware_version,
            hardware_model=self.settings.hardware_model,
            last_error="LWT unclean disconnect",
            capabilities=CAPABILITIES,
        )
        self._client.will_set(
            self.topics.lwt(self.device_id),
            lwt.model_dump_json(),
            qos=1,
            retain=True,
        )
        self._client.on_connect = self._on_connect
        self._client.on_disconnect = self._on_disconnect
        self._client.on_message = self._on_message
        # Reconnect is explicit via control API (for network fault simulation)
        self._client.reconnect_on_failure = False

        logger.info(
            "Simulator connecting to MQTT %s:%s as %s",
            self.settings.mqtt_host,
            self.settings.mqtt_port,
            self.device_id,
        )
        self._client.connect_async(self.settings.mqtt_host, self.settings.mqtt_port, keepalive=60)
        self._client.loop_start()

        self._threads = [
            threading.Thread(target=self._heartbeat_loop, name="sim-heartbeat", daemon=True),
            threading.Thread(target=self._telemetry_loop, name="sim-telemetry", daemon=True),
        ]
        for t in self._threads:
            t.start()
        # DEVICE_STARTED is emitted from _on_connect once MQTT is up

    def stop(self) -> None:
        self._stop.set()
        self._move_stop.set()
        if self._client and self._connected.is_set():
            try:
                self._publish_status(ConnectionStatus.OFFLINE, retain=True)
            except Exception:
                logger.exception("Failed to publish offline status")
            self._client.loop_stop()
            self._client.disconnect()
        self._connected.clear()

    def disconnect_mqtt(self, *, unclean: bool = True) -> None:
        """Simulate network interruption. Unclean disconnect should fire LWT."""
        if not self._client:
            return
        self._client.reconnect_on_failure = False
        if unclean:
            # Stop the network loop first so paho cannot auto-heal the socket.
            try:
                self._client.loop_stop()
            except Exception:
                logger.exception("loop_stop during unclean disconnect")
            sock = getattr(self._client, "_sock", None)
            try:
                if sock is not None:
                    sock.shutdown(2)
                    sock.close()
            except Exception:
                logger.exception("Failed forcing socket close")
            # Clear internal socket so a later reconnect starts clean
            try:
                self._client._sock = None  # type: ignore[attr-defined]
                self._client._sockpairR = None  # type: ignore[attr-defined]
                self._client._sockpairW = None  # type: ignore[attr-defined]
            except Exception:
                pass
            self._connected.clear()
            logger.warning("Simulated unclean MQTT disconnect (LWT expected)")
            return
        self._publish_status(ConnectionStatus.OFFLINE, retain=True)
        self._client.disconnect()
        try:
            self._client.loop_stop()
        except Exception:
            pass
        self._connected.clear()

    def reconnect_mqtt(self) -> None:
        if not self._client:
            return
        self._client.reconnect_on_failure = False
        try:
            self._client.loop_start()
        except Exception:
            logger.exception("loop_start on reconnect")
        try:
            self._client.reconnect()
        except Exception:
            logger.exception("Reconnect failed; using connect_async")
            self._client.connect_async(
                self.settings.mqtt_host, self.settings.mqtt_port, keepalive=60
            )

    def request_power_loss(self) -> None:
        self.hardware.set_power(False)
        self._publish_event("POWER_LOSS", "Simulated power loss", Severity.CRITICAL)
        self._publish_telemetry()

    def request_power_restore(self) -> None:
        self.hardware.set_power(True)
        self._publish_event("POWER_RESTORED", "Power restored", Severity.INFO)
        self._publish_telemetry()

    def _on_connect(
        self,
        client: mqtt.Client,
        _userdata: Any,
        _flags: Any,
        reason_code: mqtt.ReasonCode,
        _properties: Any = None,
    ) -> None:
        try:
            ok = int(reason_code) == 0
        except Exception:
            ok = str(reason_code) in {"Success", "0"}
        if not ok:
            logger.error("Simulator MQTT connect failed: %s", reason_code)
            self._connected.clear()
            return
        self._connected.set()
        client.subscribe(self.topics.commands(self.device_id), qos=1)
        logger.info("Simulator MQTT connected; subscribed to commands")
        self._publish_status(ConnectionStatus.ONLINE, retain=True)
        self._publish_event("DEVICE_STARTED", "Virtual controller online", Severity.INFO)
        self._publish_event("MQTT_CONNECTED", "Device online", Severity.INFO)
        self._publish_telemetry()

    def _on_disconnect(
        self,
        _client: mqtt.Client,
        _userdata: Any,
        _flags: Any,
        reason_code: mqtt.ReasonCode,
        _properties: Any = None,
    ) -> None:
        self._connected.clear()
        logger.warning("Simulator MQTT disconnected: %s", reason_code)

    def _on_message(
        self,
        _client: mqtt.Client,
        _userdata: Any,
        message: mqtt.MQTTMessage,
    ) -> None:
        try:
            data = json.loads(message.payload.decode("utf-8"))
            cmd = CommandMessage.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            logger.warning("Invalid command payload: %s", exc)
            self._publish_event(
                "PROTOCOL_ERROR",
                f"Invalid command payload: {exc}",
                Severity.ERROR,
            )
            return
        self._handle_command(cmd)

    def _handle_command(self, cmd: CommandMessage) -> None:
        cmd_id = str(cmd.command_id)
        with self._command_lock:
            if cmd_id in self._recent_commands:
                self._publish_ack(
                    cmd.command_id,
                    self._recent_commands[cmd_id],
                    message="Duplicate command ignored (idempotent)",
                )
                return

        issued = cmd.issued_at
        if issued.tzinfo is None:
            issued = issued.replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - issued).total_seconds()
        if age > cmd.expires_in:
            self._remember(cmd_id, CommandStatus.EXPIRED)
            self._publish_ack(cmd.command_id, CommandStatus.EXPIRED, message="Command expired")
            return

        if not self.hardware.power_ok:
            self._remember(cmd_id, CommandStatus.FAILED)
            self._publish_ack(cmd.command_id, CommandStatus.FAILED, message="Power loss")
            return

        state = self.hardware.gate_state
        if not can_accept_command(state, cmd.action):
            self._remember(cmd_id, CommandStatus.FAILED)
            self._publish_ack(
                cmd.command_id,
                CommandStatus.FAILED,
                message=f"Action {cmd.action.value} not allowed in state {state.value}",
            )
            return

        if cmd.action == CommandAction.INJECT_FAULT:
            fault = str(cmd.params.get("fault", "MOTOR_JAM"))
            self._apply_inject_fault(fault)
            self._remember(cmd_id, CommandStatus.COMPLETED)
            self._publish_ack(cmd.command_id, CommandStatus.COMPLETED, message=f"Injected {fault}")
            self._publish_telemetry()
            return

        if cmd.action == CommandAction.RESET_FAULT:
            if state == GateState.FAULT and can_transition(state, GateState.STOPPED):
                self.hardware.clear_fault_to_stopped()
                self._remember(cmd_id, CommandStatus.COMPLETED)
                self._publish_ack(cmd.command_id, CommandStatus.COMPLETED, message="Fault cleared")
                self._publish_telemetry()
            else:
                self._remember(cmd_id, CommandStatus.FAILED)
                self._publish_ack(cmd.command_id, CommandStatus.FAILED, message="Nothing to reset")
            return

        if cmd.action == CommandAction.STOP:
            interrupted = self._active_move_command_id
            self._stop_movement()
            self.hardware.apply_stop()
            if interrupted is not None:
                self._remember(str(interrupted), CommandStatus.FAILED)
                self._publish_ack(
                    interrupted,
                    CommandStatus.FAILED,
                    message="Interrupted by STOP",
                )
                self._active_move_command_id = None
            self._remember(cmd_id, CommandStatus.COMPLETED)
            self._publish_ack(cmd.command_id, CommandStatus.COMPLETED, message="Stopped")
            self._publish_event("GATE_STOPPED", "Stop command executed", Severity.WARNING)
            self._publish_telemetry()
            return

        self._remember(cmd_id, CommandStatus.ACCEPTED)
        self._publish_ack(cmd.command_id, CommandStatus.ACCEPTED, message="Accepted")
        self._start_movement(cmd)

    def _start_movement(self, cmd: CommandMessage) -> None:
        with self._move_lock:
            self._stop_movement()
            self._move_stop.clear()
            opening = cmd.action == CommandAction.OPEN
            state = self.hardware.gate_state
            if opening:
                if not can_transition(state, GateState.OPENING):
                    self._publish_ack(
                        cmd.command_id,
                        CommandStatus.FAILED,
                        message="Invalid transition to OPENING",
                    )
                    return
                self.hardware.begin_opening()
            else:
                if not can_transition(state, GateState.CLOSING):
                    self._publish_ack(
                        cmd.command_id,
                        CommandStatus.FAILED,
                        message="Invalid transition to CLOSING",
                    )
                    return
                self.hardware.begin_closing()

            self._active_move_command_id = cmd.command_id
            self._publish_ack(cmd.command_id, CommandStatus.EXECUTING, message="Moving")
            self._publish_telemetry()
            self._move_thread = threading.Thread(
                target=self._movement_loop,
                args=(cmd, opening),
                name="sim-move",
                daemon=True,
            )
            self._move_thread.start()

    def _stop_movement(self) -> None:
        self._move_stop.set()
        if self._move_thread and self._move_thread.is_alive():
            self._move_thread.join(timeout=2.0)
        self._move_thread = None

    def _movement_loop(self, cmd: CommandMessage, opening: bool) -> None:
        duration = (
            self.hardware.open_duration_sec if opening else self.hardware.close_duration_sec
        )
        start_pos = self.hardware.position_pct
        end_pos = 100.0 if opening else 0.0
        t0 = time.monotonic()
        tick = 0.1

        while not self._stop.is_set() and not self._move_stop.is_set():
            if not self.hardware.power_ok:
                self._fail_move(cmd, "Power loss during movement")
                return
            if self.hardware.motor_jam:
                self._fail_move(cmd, "Motor jam", fault=True)
                return
            if not opening and (self.hardware.obstruction or self.hardware.photoelectric):
                self.hardware.apply_stop()
                reason = "Obstruction" if self.hardware.obstruction else "Photoelectric"
                self._remember(str(cmd.command_id), CommandStatus.FAILED)
                self._publish_ack(
                    cmd.command_id, CommandStatus.FAILED, message=f"{reason} interrupt"
                )
                self._publish_event(
                    "OBSTRUCTION_DETECTED" if self.hardware.obstruction else "PHOTOELECTRIC_TRIP",
                    f"{reason} while closing",
                    Severity.WARNING,
                )
                self._publish_telemetry()
                return

            elapsed = time.monotonic() - t0
            progress = min(1.0, elapsed / max(duration, 0.01))
            position = start_pos + (end_pos - start_pos) * progress
            self.hardware.update_position(position, progress * 100.0)
            self._publish_telemetry()
            if progress >= 1.0:
                break
            time.sleep(tick)

        if self._move_stop.is_set() or self._stop.is_set():
            # STOP handler publishes the FAILED ack for the interrupted command
            if self._active_move_command_id == cmd.command_id:
                self._active_move_command_id = None
            return

        if opening:
            self.hardware.complete_open()
        else:
            self.hardware.complete_close()
        self._remember(str(cmd.command_id), CommandStatus.COMPLETED)
        self._publish_ack(cmd.command_id, CommandStatus.COMPLETED, message="Movement complete")
        self._publish_event(
            "GATE_OPENED" if opening else "GATE_CLOSED",
            "Movement completed",
            Severity.INFO,
        )
        if self._active_move_command_id == cmd.command_id:
            self._active_move_command_id = None
        self._publish_telemetry()

    def _fail_move(self, cmd: CommandMessage, message: str, *, fault: bool = False) -> None:
        self.hardware.fail_movement(fault=fault)
        self._remember(str(cmd.command_id), CommandStatus.FAILED)
        self._publish_ack(cmd.command_id, CommandStatus.FAILED, message=message)
        self._publish_event("MOVE_FAILED", message, Severity.ERROR)
        self._publish_telemetry()

    def _apply_inject_fault(self, fault: str) -> None:
        fault = fault.upper()
        if fault == "OBSTRUCTION":
            self.hardware.inject_obstruction(True)
        elif fault == "PHOTOELECTRIC":
            self.hardware.inject_photoelectric(True)
        elif fault == "SENSOR_MALFUNCTION":
            self.hardware.inject_sensor_malfunction(True)
        elif fault == "MOTOR_JAM":
            self.hardware.inject_motor_jam(True)
        elif fault == "POWER_LOSS":
            self.request_power_loss()
            return
        else:
            self.hardware.inject_motor_jam(True)
        self._publish_event("FAULT_INJECTED", f"Injected fault {fault}", Severity.WARNING)

    def _heartbeat_loop(self) -> None:
        interval = self.settings.simulator_heartbeat_interval_sec
        while not self._stop.wait(interval):
            if self._connected.is_set():
                self._publish_status(ConnectionStatus.ONLINE, retain=True)

    def _telemetry_loop(self) -> None:
        while not self._stop.wait(2.0):
            if self._connected.is_set():
                self._publish_telemetry()

    def _publish_status(self, connection: ConnectionStatus, *, retain: bool = False) -> None:
        msg = DeviceStatusMessage(
            device_id=self.device_id,
            connection=connection,
            firmware_version=self.settings.firmware_version,
            hardware_model=self.settings.hardware_model,
            last_error=None if self.hardware.power_ok else "power_loss",
            capabilities=CAPABILITIES,
        )
        self._publish(self.topics.status(self.device_id), msg.model_dump_json(), retain=retain)

    def _publish_telemetry(self) -> None:
        snap = self.hardware.snapshot()
        msg = TelemetryMessage(
            device_id=self.device_id,
            gate_state=GateState(snap["gate_state"]),
            position_pct=float(snap["position_pct"]),
            movement_progress_pct=snap["movement_progress_pct"],
            sensors=self.hardware.sensor_signals(),
            firmware_version=self.settings.firmware_version,
            uptime_sec=float(snap["uptime_sec"]),
        )
        self._publish(self.topics.telemetry(self.device_id), msg.model_dump_json(), retain=False)

    def _publish_ack(
        self,
        command_id: uuid.UUID,
        status: CommandStatus,
        message: str | None = None,
    ) -> None:
        msg = CommandAckMessage(
            command_id=command_id,
            device_id=self.device_id,
            status=status,
            message=message,
            gate_state=self.hardware.gate_state,
        )
        self._publish(self.topics.ack(self.device_id), msg.model_dump_json(), retain=False)

    def _publish_event(self, event_type: str, message: str, severity: Severity) -> None:
        msg = DeviceEventMessage(
            event_id=uuid.uuid4(),
            device_id=self.device_id,
            event_type=event_type,
            severity=severity,
            gate_state=self.hardware.gate_state,
            message=message,
        )
        self._publish(self.topics.events(self.device_id), msg.model_dump_json(), retain=False)

    def _publish(self, topic: str, payload: str, *, retain: bool = False) -> None:
        if not self._client:
            return
        info = self._client.publish(topic, payload, qos=1, retain=retain)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            logger.error("Publish failed topic=%s rc=%s", topic, info.rc)

    def _remember(self, command_id: str, status: CommandStatus) -> None:
        with self._command_lock:
            self._recent_commands[command_id] = status
            while len(self._recent_commands) > 200:
                self._recent_commands.popitem(last=False)
