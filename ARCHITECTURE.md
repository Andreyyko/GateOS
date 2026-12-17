# GateOS Architecture

## Goals

1. **Hardware independence** — backend and frontend do not know whether a device is a Python simulator or ESP32-S3.
2. **Backend as source of truth** — authorization, command lifecycle, persisted state, and events live in the API + PostgreSQL.
3. **Realistic device behavior** — the simulator is a separate process that moves over time and publishes telemetry via MQTT.
4. **Safety-conscious design** — STOP has priority; sensor failure ≠ clear path; network loss must not trigger movement.

## Services

| Service | Responsibility |
|---------|----------------|
| `apps/web` | Dashboard UI. Issues REST commands; renders state from API/WebSocket only. |
| `apps/api` | Auth, domain CRUD, command orchestration, MQTT bridge, WebSocket fan-out. |
| `apps/simulator` | Virtual controller: state machine, sensors, telemetry, fault API. |
| `firmware/esp32-s3` | ESP-IDF demo firmware + Wokwi diagram (same MQTT protocol). |
| `packages/gpio-config` | Central lab board pin map (generates TS + C headers). |
| `mosquitto` | MQTT broker with auth + ACL. |
| `postgres` | Durable storage for users, orgs, sites, gates, devices, commands, events. |

## Device Abstraction Layer (DAL)

The DAL is the **MQTT protocol + shared schemas** in `packages/protocol` (`gateos-protocol`).

- Topics: `gateos/devices/{device_id}/{commands|ack|telemetry|status|events|lwt}`
- Messages: Pydantic models (`CommandMessage`, `CommandAckMessage`, `TelemetryMessage`, …)
- State machine: allowed transitions in `gateos_protocol.state_machine`

The API publishes commands and consumes ack/telemetry/status/events. It never imports simulator internals.

Future ESP32 firmware implements the same topics and JSON schemas (documented in `docs/MQTT_PROTOCOL.md`).

## Data flow — OPEN gate

```
User → Web (REST POST /gates/{id}/commands)
     → API (authz + state check + persist Command PENDING)
     → MQTT publish .../commands (QoS 1, not retained)
     → Simulator ACK (ACCEPTED / EXECUTING)
     → Simulator state OPENING, publishes telemetry (position over time)
     → API updates DB + WebSocket notify
     → Web animates from reported position
     → Simulator OPEN + COMPLETED ack
```

**ACK ≠ COMPLETED.** The UI must wait for telemetry / command status.

## Gate state machine

States: `CLOSED`, `OPENING`, `OPEN`, `CLOSING`, `STOPPED`, `FAULT`, `UNKNOWN`.

Canonical transitions (simplified):

```
CLOSED ──OPEN──► OPENING ──done──► OPEN
OPEN ──CLOSE──► CLOSING ──done──► CLOSED
OPENING|CLOSING ──STOP──► STOPPED
OPENING|CLOSING ──fault/obstruction──► FAULT
* ──disconnect──► reported UNKNOWN / connection OFFLINE (do not assume prior state)
```

Invalid transitions are rejected. Conflicting simultaneous commands are refused; STOP preempts movement.

## Domain model (Phase 2+)

```
Organization ─┬─ Site ─┬─ Gate ─── Device (N:M-ready via association)
              │        └─ AccessCode
              └─ User (roles: OWNER | ADMIN | GUEST)

Device ── Command / DeviceEvent / Sensor snapshot
Automation ── conditions + actions + execution history
AuditLog ── security-sensitive actions
```

Gates and devices are related but not forced 1:1 so multi-actuator controllers can be added later.

## Access control & automations (Phase 6+)

- **Access codes** store bcrypt PIN hashes only. Create returns plaintext once. Redeem rate-limits via failed-attempt lockout, writes `AccessAttempt`, audits, and optionally issues `OPEN` through the normal command path.
- **Automations** are declarative JSON: allowlisted condition types (`gate_state`, `open_duration_sec`, `device_connection`, `sensor`, `sensors_clear_for_close`) and actions (`issue_command` OPEN/CLOSE/STOP, `record_event`). No user scripts.
- Auto-`CLOSE` re-checks sensor **presence** + clear signals + heartbeat/telemetry freshness immediately before MQTT publish.
- An in-process tick (≈5s) evaluates open-duration rules; MQTT telemetry/status hooks evaluate sensor/offline rules.

## Real-time channels

- **MQTT**: device ↔ backend only.
- **WebSocket**: backend ↔ frontend (authorized org subscriptions; JWT query param).
- Frontend never talks MQTT directly in v1 (keeps credentials and ACL simpler).
- Events: `device.updated`, `gate.updated`, `telemetry`, `command.updated`, `event.created`, `automation.executed`.

## Disconnection semantics

- Devices set MQTT Last Will → `status` / `lwt` OFFLINE on unclean disconnect.
- Backend marks device offline when LWT fires or heartbeat TTL expires.
- Gate `reported_state` is kept historically; `effective_ui_state` becomes `UNKNOWN` when offline.
- Never auto-issue CLOSE on network restore without explicit policy + safety checks.

## Safety (summary)

See `docs/SAFETY.md`. Simulator implements logical safety (STOP priority, obstruction → interrupt). Physical emergency stop and motor interlocks must exist independently in hardware before any real deployment.
