"""MQTT topic helpers. Keep stable for ESP32 firmware compatibility."""

from __future__ import annotations


class TopicBuilder:
    """Build and parse GateOS device topics.

    Topic layout:
      gateos/devices/{device_id}/commands
      gateos/devices/{device_id}/ack
      gateos/devices/{device_id}/telemetry
      gateos/devices/{device_id}/status
      gateos/devices/{device_id}/events
      gateos/devices/{device_id}/lwt
    """

    def __init__(self, prefix: str = "gateos") -> None:
        self.prefix = prefix.rstrip("/")

    def _device_root(self, device_id: str) -> str:
        if not device_id or "/" in device_id:
            raise ValueError(f"Invalid device_id: {device_id!r}")
        return f"{self.prefix}/devices/{device_id}"

    def commands(self, device_id: str) -> str:
        return f"{self._device_root(device_id)}/commands"

    def ack(self, device_id: str) -> str:
        return f"{self._device_root(device_id)}/ack"

    def telemetry(self, device_id: str) -> str:
        return f"{self._device_root(device_id)}/telemetry"

    def status(self, device_id: str) -> str:
        return f"{self._device_root(device_id)}/status"

    def events(self, device_id: str) -> str:
        return f"{self._device_root(device_id)}/events"

    def lwt(self, device_id: str) -> str:
        return f"{self._device_root(device_id)}/lwt"

    def commands_wildcard(self) -> str:
        return f"{self.prefix}/devices/+/commands"

    def ack_wildcard(self) -> str:
        return f"{self.prefix}/devices/+/ack"

    def telemetry_wildcard(self) -> str:
        return f"{self.prefix}/devices/+/telemetry"

    def status_wildcard(self) -> str:
        return f"{self.prefix}/devices/+/status"

    def events_wildcard(self) -> str:
        return f"{self.prefix}/devices/+/events"

    def lwt_wildcard(self) -> str:
        return f"{self.prefix}/devices/+/lwt"

    def parse_device_id(self, topic: str) -> str | None:
        """Extract device_id from a topic under this prefix."""
        parts = topic.split("/")
        # [prefix, devices, device_id, leaf]
        if len(parts) >= 4 and parts[0] == self.prefix and parts[1] == "devices":
            return parts[2]
        return None
