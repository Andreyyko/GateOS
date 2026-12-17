"""GateOS FastAPI entrypoint."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_router
from app.api.routes import ws as ws_routes
from app.core.config import get_settings
from app.db.session import check_database
from app.mqtt.bridge import get_mqtt_bridge, set_mqtt_bridge

logger = logging.getLogger("gateos.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    settings.validate_for_runtime()
    logger.info(
        "GateOS API starting (phase 9)",
        extra={"environment": settings.environment, "mqtt_host": settings.mqtt_host},
    )
    bridge = None
    runner_started = False
    if settings.mqtt_enabled and settings.environment != "test":
        bridge = get_mqtt_bridge()
        await bridge.start()
    if settings.environment != "test":
        from app.services.automation_engine import start_runner

        await start_runner(interval_sec=5.0)
        runner_started = True
    try:
        yield
    finally:
        if runner_started:
            from app.services.automation_engine import stop_runner

            await stop_runner()
        if bridge is not None:
            await bridge.stop()
            set_mqtt_bridge(None)
        logger.info("GateOS API shutting down")


def create_app() -> FastAPI:
    settings = get_settings()
    application = FastAPI(
        title="GateOS API",
        description="Smart gate automation platform — source of truth for devices, commands, and events.",
        version="0.9.0",
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(StarletteHTTPException)
    async def http_exception_handler(_request: Request, exc: StarletteHTTPException):
        detail = exc.detail
        if isinstance(detail, dict) and "error" in detail:
            return JSONResponse(status_code=exc.status_code, content=detail)
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": "http_error", "message": str(detail)}},
        )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(_request: Request, exc: RequestValidationError):
        details = []
        for err in exc.errors():
            item = {k: v for k, v in err.items() if k != "ctx"}
            ctx = err.get("ctx")
            if isinstance(ctx, dict):
                item["ctx"] = {
                    key: (str(val) if not isinstance(val, (str, int, float, bool, type(None))) else val)
                    for key, val in ctx.items()
                }
            details.append(item)
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed",
                    "details": details,
                }
            },
        )

    @application.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "service": "gateos-api",
            "version": "0.9.0",
            "phase": 9,
        }

    @application.get("/ready")
    async def ready() -> dict[str, Any]:
        s = get_settings()
        db_ok = await check_database()
        mqtt_ok: bool | str
        if not s.mqtt_enabled or s.environment == "test":
            mqtt_ok = "disabled"
        else:
            mqtt_ok = get_mqtt_bridge().is_connected
        ready_ok = db_ok and (mqtt_ok is True or mqtt_ok == "disabled")
        return {
            "status": "ready" if ready_ok else "degraded",
            "checks": {
                "config": True,
                "database": db_ok,
                "mqtt": mqtt_ok,
            },
            "mqtt_host": s.mqtt_host,
            "mqtt_port": s.mqtt_port,
        }

    application.include_router(api_router)
    application.include_router(ws_routes.router)
    return application


app = create_app()
