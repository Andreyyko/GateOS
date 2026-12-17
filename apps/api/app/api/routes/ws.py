"""Authenticated WebSocket endpoint for realtime UI updates."""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.security import safe_decode_token
from app.db.session import get_session_factory
from app.models.user import OrganizationMembership, User
from app.websockets.hub import get_ws_hub

logger = logging.getLogger("gateos.ws.route")
router = APIRouter(tags=["websocket"])


async def _reject(websocket: WebSocket, code: int, reason: str) -> None:
    """Accept then close so clients always get a deterministic close code."""
    await websocket.accept()
    await websocket.close(code=code, reason=reason)


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(...),
    organization_id: UUID = Query(...),
) -> None:
    payload = safe_decode_token(token)
    if not payload or payload.get("type") != "access":
        await _reject(websocket, 4401, "invalid_token")
        return
    try:
        user_id = UUID(payload["sub"])
    except (KeyError, ValueError):
        await _reject(websocket, 4401, "invalid_token_subject")
        return

    Session = get_session_factory()
    async with Session() as db:
        user = await db.get(User, user_id)
        if user is None or not user.is_active:
            await _reject(websocket, 4401, "user_inactive")
            return
        if not user.is_superuser:
            membership = await db.execute(
                select(OrganizationMembership).where(
                    OrganizationMembership.user_id == user_id,
                    OrganizationMembership.organization_id == organization_id,
                )
            )
            if membership.scalar_one_or_none() is None:
                await _reject(websocket, 4403, "not_a_member")
                return

    hub = get_ws_hub()
    await hub.connect(organization_id, websocket)
    try:
        await websocket.send_json(
            {
                "event": "connected",
                "data": {"organization_id": str(organization_id)},
            }
        )
        while True:
            # Keepalive / client pings; ignore payload content for now
            await websocket.receive_text()
    except WebSocketDisconnect:
        await hub.disconnect(organization_id, websocket)
    except Exception:
        logger.exception("WebSocket error")
        await hub.disconnect(organization_id, websocket)
