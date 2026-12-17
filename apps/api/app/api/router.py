"""API v1 router aggregation."""

from fastapi import APIRouter

from app.api.routes import (
    access,
    auth,
    automations,
    commands,
    devices,
    gates,
    organizations,
    sites,
    users,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(organizations.router)
api_router.include_router(sites.router)
api_router.include_router(gates.router)
api_router.include_router(devices.router)
api_router.include_router(commands.router)
api_router.include_router(access.router)
api_router.include_router(automations.router)
