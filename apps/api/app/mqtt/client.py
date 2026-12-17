"""Paho MQTT client wrapper for the GateOS API (device-agnostic)."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

import paho.mqtt.client as mqtt

from app.core.config import Settings
from gateos_protocol.topics import TopicBuilder

logger = logging.getLogger("gateos.mqtt.client")

MessageHandler = Callable[[str, bytes], None]


class MqttClient:
    """Threaded MQTT client. Publishes commands; receives device traffic."""

    def __init__(
        self,
        settings: Settings,
        on_message: MessageHandler,
    ) -> None:
        self.settings = settings
        self.topics = TopicBuilder(settings.mqtt_topic_prefix)
        self._on_message = on_message
        self._connected = threading.Event()
        self._client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=settings.mqtt_client_id_backend,
            protocol=mqtt.MQTTv311,
            clean_session=True,
        )
        self._client.username_pw_set(settings.mqtt_username, settings.mqtt_password)
        if settings.mqtt_tls:
            self._configure_tls()
        self._client.on_connect = self._handle_connect
        self._client.on_disconnect = self._handle_disconnect
        self._client.on_message = self._handle_message

    def _configure_tls(self) -> None:
        """Enable MQTT over TLS when MQTT_TLS=true (typically port 8883)."""
        import ssl

        self._client.tls_set(
            ca_certs=self.settings.mqtt_tls_ca_certs,
            certfile=self.settings.mqtt_tls_certfile,
            keyfile=self.settings.mqtt_tls_keyfile,
            tls_version=ssl.PROTOCOL_TLS_CLIENT,
        )
        if self.settings.mqtt_tls_insecure:
            logger.warning("MQTT TLS certificate verification disabled (mqtt_tls_insecure=true)")
            self._client.tls_insecure_set(True)
        logger.info(
            "MQTT TLS enabled ca=%s cert=%s",
            self.settings.mqtt_tls_ca_certs,
            self.settings.mqtt_tls_certfile,
        )

    @property
    def is_connected(self) -> bool:
        return self._connected.is_set()

    def start(self) -> None:
        logger.info(
            "Connecting MQTT client to %s:%s tls=%s",
            self.settings.mqtt_host,
            self.settings.mqtt_port,
            self.settings.mqtt_tls,
        )
        self._client.connect_async(self.settings.mqtt_host, self.settings.mqtt_port, keepalive=60)
        self._client.loop_start()

    def stop(self) -> None:
        try:
            self._client.loop_stop()
            self._client.disconnect()
        except Exception:
            logger.exception("Error stopping MQTT client")
        self._connected.clear()

    def publish(self, topic: str, payload: str | bytes, *, qos: int = 1, retain: bool = False) -> None:
        if isinstance(payload, str):
            payload = payload.encode("utf-8")
        info = self._client.publish(topic, payload, qos=qos, retain=retain)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            logger.error("MQTT publish failed topic=%s rc=%s", topic, info.rc)

    def _handle_connect(
        self,
        client: mqtt.Client,
        _userdata: Any,
        _flags: Any,
        reason_code: mqtt.ReasonCode,
        _properties: Any = None,
    ) -> None:
        if reason_code != 0 and str(reason_code) not in {"Success", "0"}:
            # paho v2 ReasonCode compares oddly; treat numeric 0 as success
            try:
                ok = int(reason_code) == 0
            except Exception:
                ok = False
            if not ok:
                logger.error("MQTT connect failed: %s", reason_code)
                self._connected.clear()
                return

        self._connected.set()
        subscriptions = [
            (self.topics.status_wildcard(), 1),
            (self.topics.telemetry_wildcard(), 1),
            (self.topics.events_wildcard(), 1),
            (self.topics.ack_wildcard(), 1),
            (self.topics.lwt_wildcard(), 1),
        ]
        client.subscribe(subscriptions)
        logger.info("MQTT connected; subscribed to device wildcards")

    def _handle_disconnect(
        self,
        _client: mqtt.Client,
        _userdata: Any,
        _flags: Any,
        reason_code: mqtt.ReasonCode,
        _properties: Any = None,
    ) -> None:
        self._connected.clear()
        logger.warning("MQTT disconnected: %s", reason_code)

    def _handle_message(
        self,
        _client: mqtt.Client,
        _userdata: Any,
        message: mqtt.MQTTMessage,
    ) -> None:
        try:
            self._on_message(message.topic, message.payload)
        except Exception:
            logger.exception("Unhandled MQTT message error topic=%s", message.topic)
