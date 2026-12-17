# GateOS ESP32-S3 Lab Firmware

ESP-IDF firmware that speaks the **same** GateOS MQTT protocol as the Python simulator.

## Build

```bash
../../scripts/wokwi/build_firmware.sh
```

Requires local `IDF_PATH` or Docker (`espressif/idf:v5.2.1`).

## Configure

Defaults in `main/config.h` (device id, MQTT URI, Wi‑Fi). Override at compile time for production.

Register `esp32-s3-lab-001` (or your id) as a device in GateOS before telemetry is accepted.

## Wokwi

- Lab pin map (limits / sensors): root `diagram.json` — see `docs/WOKWI_SETUP.md`
- **DoorHan V1** dry-contact START/PED demo: [`doorhan-v1/`](doorhan-v1/) + IRL guide [`docs/DOORHAN_V1_WIRING.md`](../../docs/DOORHAN_V1_WIRING.md)
