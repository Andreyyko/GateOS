"""Application settings loaded from environment."""

from __future__ import annotations

import logging
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger("gateos.config")

_INSECURE_SECRETS = {
    "change-me-to-a-long-random-secret-key-in-production",
    "ci-test-secret",
    "test-secret-key-phase3",
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: str = "development"
    log_level: str = "INFO"
    secret_key: str = "change-me-to-a-long-random-secret-key-in-production"
    access_token_expire_minutes: int = 60
    refresh_token_expire_days: int = 7
    api_cors_origins: str = "http://localhost:3000"

    database_url: str = (
        "postgresql+asyncpg://gateos:gateos_dev_password_change_me@localhost:5432/gateos"
    )
    database_url_sync: str = (
        "postgresql://gateos:gateos_dev_password_change_me@localhost:5432/gateos"
    )

    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str = "gateos_backend"
    mqtt_password: str = "mqtt_backend_password_change_me"
    mqtt_client_id_backend: str = "gateos-api"
    mqtt_topic_prefix: str = "gateos"
    mqtt_heartbeat_ttl_sec: float = 30.0
    mqtt_enabled: bool = True
    # Production TLS (optional). When mqtt_tls=true, clients should use port 8883.
    mqtt_tls: bool = False
    mqtt_tls_ca_certs: str | None = None
    mqtt_tls_certfile: str | None = None
    mqtt_tls_keyfile: str | None = None
    mqtt_tls_insecure: bool = Field(
        default=False,
        description="Allow insecure TLS (dev only). Forbidden in production.",
    )

    @field_validator("secret_key")
    @classmethod
    def secret_not_empty(cls, value: str) -> str:
        if not value or len(value) < 16:
            raise ValueError("SECRET_KEY must be at least 16 characters")
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.api_cors_origins.split(",") if o.strip()]

    def validate_for_runtime(self) -> None:
        """Fail fast on unsafe production configuration."""
        if self.environment == "production":
            if self.secret_key in _INSECURE_SECRETS or "change-me" in self.secret_key:
                raise RuntimeError("Refusing to start: insecure SECRET_KEY in production")
            if self.mqtt_tls_insecure:
                raise RuntimeError("Refusing to start: MQTT_TLS_INSECURE in production")
            if "localhost" in self.database_url:
                logger.warning("DATABASE_URL points at localhost in production")
            if not self.mqtt_tls:
                logger.warning("MQTT_TLS is disabled in production — prefer TLS + ACL")


@lru_cache
def get_settings() -> Settings:
    return Settings()
