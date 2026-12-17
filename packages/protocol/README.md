# gateos-protocol

Shared MQTT contracts for GateOS backend, Python simulator, and future ESP32 firmware.

This package defines topic helpers and Pydantic message schemas so the API and
simulator never diverge on wire format. Firmware should implement the same
schemas documented in `docs/MQTT_PROTOCOL.md`.
