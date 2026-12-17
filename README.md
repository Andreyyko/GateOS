# GateOS — Smart Gate Automation Platform

GateOS is a production-minded IoT platform for monitoring and controlling automated gates.

This is a **real software system**: FastAPI backend, PostgreSQL, MQTT (Mosquitto), an independent Python virtual device simulator, and a Next.js dashboard. The frontend never invents device state — the backend is the source of truth, and devices speak a stable MQTT protocol designed so an ESP32-S3 can replace the simulator later without rewriting the API or UI.

## Features (v0.8)

- Real-time gate status and commands (OPEN / CLOSE / STOP) over MQTT
- Multi-site, multi-gate, multi-device registry with JWT roles
- Temporary access PIN codes (hashed, expiring, one-time, attempt history)
- Declarative automations (auto-close with sensor safety, offline notify)
- Event history, diagnostics, and simulator fault injection
- Hardware Lab: ESP32-S3 board, circuit wiring, live GPIO diagnostics
- ESP-IDF firmware workspace + optional Wokwi CLI scenarios
- WebSocket fan-out for live dashboard updates

## Architecture (high level)

```
┌─────────┐     REST / WS      ┌─────────┐     MQTT      ┌────────────┐
│  Next.js │ ◄──────────────► │ FastAPI │ ◄──────────► │  Mosquitto │
│   web    │                   │   api   │              │   broker   │
└─────────┘                   └────┬────┘              └─────▲──────┘
                                   │                         │
                                   ▼                         │
                             ┌──────────┐                    │
                             │PostgreSQL│           ┌────────┴────────┐
                             └──────────┘           │ Python simulator │
                                                    │ (or ESP32 later) │
                                                    └─────────────────┘
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for service boundaries, the device abstraction layer, and the gate state machine.

## Quick start

```bash
cp .env.example .env
docker compose up --build
```

Wait until `api`, `simulator`, `postgres`, and `mosquitto` are healthy, then open the dashboard.

| Service    | URL / port                 |
|-----------|-----------------------------|
| Web       | http://localhost:3000       |
| API       | http://localhost:8000       |
| API docs  | http://localhost:8000/docs  |
| Simulator | http://localhost:8100/health |
| MQTT      | localhost:1883              |
| Postgres  | localhost:5433 (host map)   |

```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
curl http://localhost:8100/health
./scripts/verify_stack.sh
```

Demo login (seeded on API start):

| Field | Value |
|-------|--------|
| Email | `owner@gateos.example` |
| Password | `GateOS-Dev-Owner-1` |
| Device | `sim-gate-001` |

## Dashboard

Open http://localhost:3000 and sign in with the demo owner account.

- **Overview** — gate counts, device online/offline, recent events
- **Gates / Simulator** — live position visualization + OPEN/CLOSE/STOP via API→MQTT
- **Devices / Diagnostics / Events / Settings** — backend-backed views with WebSocket refresh
- **Hardware Lab** — Circuit View, Virtual Controller, Live Diagnostics (telemetry-driven)
- **Access** — hashed PIN codes, expiry, one-time use, redeem → OPEN, attempt history
- **Automations** — allowlisted rules (auto-close with sensor safety, offline notify)

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — system design
- [docs/MQTT_PROTOCOL.md](docs/MQTT_PROTOCOL.md) — device wire protocol (ESP32 contract)
- [docs/HARDWARE_INTEGRATION.md](docs/HARDWARE_INTEGRATION.md) — ESP32-S3 path
- [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) — local dev, tests, troubleshooting
- [docs/SAFETY.md](docs/SAFETY.md) — simulated vs hardware safety
- [docs/LIMITATIONS.md](docs/LIMITATIONS.md) — known limits
- [docs/HARDWARE_LAB.md](docs/HARDWARE_LAB.md) — Hardware Lab UI
- [docs/GPIO_MAPPING.md](docs/GPIO_MAPPING.md) — lab board pin map
- [docs/WOKWI_SETUP.md](docs/WOKWI_SETUP.md) — Wokwi CLI / CI
- [docs/ESP32_IMPLEMENTATION_PLAN.md](docs/ESP32_IMPLEMENTATION_PLAN.md) — physical firmware path

## Development phases

| Phase | Focus |
|-------|--------|
| 1–7 | Platform through docs / clean-room verify ✅ |
| 8 | Hardware Lab, ESP32-S3 firmware workspace, Wokwi prep ✅ |

## Tests

```bash
# Inside Compose
docker compose exec api pytest -q
docker compose exec simulator pytest -q

# Host protocol package
cd packages/protocol && pip install -e ".[dev]" && pytest -q

# Stack Definition-of-Done smoke
./scripts/verify_stack.sh

# Playwright (requires browsers: npx playwright install chromium)
cd apps/web && npm install && npx playwright test
```

## Important dependency choices

| Choice | Why |
|--------|-----|
| FastAPI + Pydantic v2 | Typed APIs, validation, OpenAPI |
| SQLAlchemy 2 + Alembic | Async ORM + migrations |
| paho-mqtt 2.x | Mature MQTT client for API + simulator |
| Eclipse Mosquitto 2.0 | Lightweight broker with ACL + auth |
| Next.js 15 App Router | Clear API boundary + App Router UI |
| PostgreSQL 16 | Durable source of truth for events/commands |

## License

Proprietary / project use — adjust as needed.
