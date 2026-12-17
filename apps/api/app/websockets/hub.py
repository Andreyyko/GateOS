"""In-process WebSocket fan-out for authorized org subscribers."""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any
from uuid import UUID

from fastapi import WebSocket

logger = logging.getLogger("gateos.ws")


class ConnectionManager:
    def __init__(self) -> None:
        self._rooms: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, org_id: UUID, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._rooms[org_id].add(websocket)
        logger.info("WS connected org=%s (room=%s)", org_id, len(self._rooms[org_id]))

    async def disconnect(self, org_id: UUID, websocket: WebSocket) -> None:
        async with self._lock:
            room = self._rooms.get(org_id)
            if not room:
                return
            room.discard(websocket)
            if not room:
                self._rooms.pop(org_id, None)
        logger.info("WS disconnected org=%s", org_id)

    async def broadcast(self, org_id: UUID, event: str, data: dict[str, Any]) -> None:
        payload = {"event": event, "data": data}
        async with self._lock:
            sockets = list(self._rooms.get(org_id, set()))
        stale: list[WebSocket] = []
        for ws in sockets:
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            await self.disconnect(org_id, ws)

    def stats(self) -> dict[str, int]:
        return {str(k): len(v) for k, v in self._rooms.items()}


_hub: ConnectionManager | None = None


def get_ws_hub() -> ConnectionManager:
    global _hub
    if _hub is None:
        _hub = ConnectionManager()
    return _hub
