"""Simulator process: MQTT virtual device + developer fault/control API."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from gateos_simulator.config import get_settings
from gateos_simulator.device import VirtualDevice

logger = logging.getLogger("gateos.simulator")

_device: VirtualDevice | None = None


def get_device() -> VirtualDevice:
    if _device is None:
        raise RuntimeError("Simulator device not started")
    return _device


class FaultRequest(BaseModel):
    fault: str = Field(
        description="OBSTRUCTION | PHOTOELECTRIC | SENSOR_MALFUNCTION | MOTOR_JAM | POWER_LOSS"
    )


class SpeedConfigRequest(BaseModel):
    open_duration_sec: float = Field(ge=0.5, le=120.0)
    close_duration_sec: float = Field(ge=0.5, le=120.0)


def create_app(device: VirtualDevice) -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        device.stop()

    app = FastAPI(
        title="GateOS Simulator Control",
        description="Developer-only control panel for the independent virtual controller.",
        version="0.7.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "gateos-simulator",
            "device_id": settings.simulator_device_id,
            "phase": 9,
            "mqtt_connected": device.mqtt_connected,
            "gate_state": device.hardware.gate_state.value,
            "position_pct": device.hardware.position_pct,
        }

    @app.get("/info")
    async def info() -> dict[str, Any]:
        return {
            "device_id": settings.simulator_device_id,
            "device_name": settings.simulator_device_name,
            "firmware_version": settings.firmware_version,
            "hardware_model": settings.hardware_model,
            "open_duration_sec": device.hardware.open_duration_sec,
            "close_duration_sec": device.hardware.close_duration_sec,
            "heartbeat_interval_sec": settings.simulator_heartbeat_interval_sec,
            "mqtt_host": settings.mqtt_host,
            "mqtt_port": settings.mqtt_port,
            "mqtt_connected": device.mqtt_connected,
            "hardware": device.hardware.snapshot(),
        }

    @app.post("/config/speed")
    async def set_speed(body: SpeedConfigRequest) -> dict[str, Any]:
        with device.hardware._lock:
            device.hardware.open_duration_sec = body.open_duration_sec
            device.hardware.close_duration_sec = body.close_duration_sec
        return {
            "ok": True,
            "open_duration_sec": device.hardware.open_duration_sec,
            "close_duration_sec": device.hardware.close_duration_sec,
        }

    @app.get("/telemetry")
    async def telemetry() -> dict[str, Any]:
        return device.hardware.snapshot()

    @app.post("/faults")
    async def inject_fault(body: FaultRequest) -> dict[str, Any]:
        device._apply_inject_fault(body.fault)
        device._publish_telemetry()
        return {"ok": True, "fault": body.fault, "hardware": device.hardware.snapshot()}

    @app.post("/faults/clear")
    async def clear_faults() -> dict[str, Any]:
        device.hardware.inject_obstruction(False)
        device.hardware.inject_photoelectric(False)
        device.hardware.inject_sensor_malfunction(False)
        device.hardware.inject_motor_jam(False)
        if not device.hardware.power_ok:
            device.request_power_restore()
        device._publish_telemetry()
        return {"ok": True, "hardware": device.hardware.snapshot()}

    @app.post("/network/disconnect")
    async def network_disconnect(unclean: bool = True) -> dict[str, str]:
        device.disconnect_mqtt(unclean=unclean)
        return {"status": "disconnected", "unclean": str(unclean)}

    @app.post("/network/reconnect")
    async def network_reconnect() -> dict[str, str]:
        device.reconnect_mqtt()
        return {"status": "reconnect_requested"}

    @app.post("/power/loss")
    async def power_loss() -> dict[str, str]:
        device.request_power_loss()
        return {"status": "power_loss"}

    @app.post("/power/restore")
    async def power_restore() -> dict[str, str]:
        device.request_power_restore()
        return {"status": "power_restored"}

    return app


def main() -> None:
    global _device
    settings = get_settings()
    logging.basicConfig(level=logging.INFO)
    logger.info(
        "Starting GateOS simulator (Phase 3)",
        extra={"device_id": settings.simulator_device_id},
    )
    _device = VirtualDevice(settings)
    _device.start()
    app = create_app(_device)
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=settings.simulator_fault_api_port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
