"""MQTT ↔ asyncio bridge: background paho thread + async DB worker."""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.db.session import get_session_factory
from app.models.device import Device
from app.models.enums import ConnectionStatus
from app.mqtt.client import MqttClient
from app.mqtt.handlers import dispatch_message
from gateos_protocol.topics import TopicBuilder

logger = logging.getLogger("gateos.mqtt.bridge")


@dataclass
class InboundMessage:
    topic: str
    payload: bytes
    received_at: datetime


class MqttBridge:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.topics = TopicBuilder(self.settings.mqtt_topic_prefix)
        self._queue: asyncio.Queue[InboundMessage] = asyncio.Queue(maxsize=5000)
        self._loop: asyncio.AbstractEventLoop | None = None
        self._client: MqttClient | None = None
        self._worker_task: asyncio.Task[None] | None = None
        self._stale_task: asyncio.Task[None] | None = None
        self._expire_task: asyncio.Task[None] | None = None
        self._running = False
        self.heartbeat_ttl_sec = float(
            getattr(self.settings, "mqtt_heartbeat_ttl_sec", 30.0)
        )

    @property
    def is_connected(self) -> bool:
        return bool(self._client and self._client.is_connected)

    async def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._loop = asyncio.get_running_loop()
        self._client = MqttClient(self.settings, on_message=self._on_mqtt_message)
        self._client.start()
        self._worker_task = asyncio.create_task(self._worker(), name="mqtt-worker")
        self._stale_task = asyncio.create_task(self._stale_watcher(), name="mqtt-stale")
        self._expire_task = asyncio.create_task(self._expire_watcher(), name="cmd-expire")
        logger.info("MQTT bridge started")

    async def stop(self) -> None:
        self._running = False
        for task in (self._worker_task, self._stale_task, getattr(self, "_expire_task", None)):
            if task is None:
                continue
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        if self._client:
            self._client.stop()
        logger.info("MQTT bridge stopped")

    def publish_command(self, device_external_id: str, payload: dict[str, Any]) -> None:
        if not self._client:
            raise RuntimeError("MQTT bridge not started")
        topic = self.topics.commands(device_external_id)
        # Safety: never retain movement commands
        self._client.publish(topic, json.dumps(payload), qos=1, retain=False)

    def _on_mqtt_message(self, topic: str, payload: bytes) -> None:
        if not self._loop or not self._running:
            return
        msg = InboundMessage(
            topic=topic,
            payload=payload,
            received_at=datetime.now(timezone.utc),
        )

        def _enqueue() -> None:
            try:
                self._queue.put_nowait(msg)
            except asyncio.QueueFull:
                logger.error("MQTT inbound queue full; dropping topic=%s", topic)

        self._loop.call_soon_threadsafe(_enqueue)

    async def _worker(self) -> None:
        Session = get_session_factory()
        while self._running:
            msg = await self._queue.get()
            try:
                data = json.loads(msg.payload.decode("utf-8"))
                if not isinstance(data, dict):
                    logger.warning("Non-object MQTT JSON on %s", msg.topic)
                    continue
                async with Session() as db:
                    await dispatch_message(db, self.topics, msg.topic, data)
                    await db.commit()
            except json.JSONDecodeError:
                logger.warning("Invalid JSON on topic=%s", msg.topic)
            except Exception:
                logger.exception("Failed processing MQTT topic=%s", msg.topic)

    async def _stale_watcher(self) -> None:
        """Mark ONLINE devices OFFLINE when heartbeat TTL expires (no LWT case)."""
        Session = get_session_factory()
        while self._running:
            await asyncio.sleep(5)
            cutoff = datetime.now(timezone.utc) - timedelta(seconds=self.heartbeat_ttl_sec)
            try:
                async with Session() as db:
                    result = await db.execute(
                        select(Device).where(
                            Device.connection_status == ConnectionStatus.ONLINE
                        )
                    )
                    changed = False
                    for device in result.scalars().all():
                        hb = device.last_heartbeat_at
                        if hb is None:
                            continue
                        if hb.tzinfo is None:
                            hb = hb.replace(tzinfo=timezone.utc)
                        if hb < cutoff:
                            device.connection_status = ConnectionStatus.OFFLINE
                            changed = True
                            logger.warning(
                                "Device %s heartbeat stale; marked OFFLINE",
                                device.external_id,
                            )
                    if changed:
                        await db.commit()
            except Exception:
                logger.exception("Stale heartbeat watcher failed")

    async def _expire_watcher(self) -> None:
        from app.services.command_service import expire_stale_commands

        Session = get_session_factory()
        while self._running:
            await asyncio.sleep(2)
            try:
                async with Session() as db:
                    n = await expire_stale_commands(db)
                    if n:
                        logger.info("Expired %s pending command(s)", n)
            except Exception:
                logger.exception("Command expiry watcher failed")


_bridge: MqttBridge | None = None


def get_mqtt_bridge() -> MqttBridge:
    global _bridge
    if _bridge is None:
        _bridge = MqttBridge()
    return _bridge


def set_mqtt_bridge(bridge: MqttBridge | None) -> None:
    global _bridge
    _bridge = bridge
