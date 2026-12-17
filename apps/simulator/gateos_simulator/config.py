"""Simulator configuration from environment."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class SimulatorSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_simulator_username: str = "gateos_device"
    mqtt_simulator_password: str = "mqtt_device_password_change_me"
    mqtt_topic_prefix: str = "gateos"
    mqtt_tls: bool = False
    mqtt_tls_ca_certs: str | None = None
    mqtt_tls_insecure: bool = False

    simulator_device_id: str = "sim-gate-001"
    simulator_device_name: str = "Virtual Gate Controller 1"
    simulator_open_duration_sec: float = 5.0
    simulator_close_duration_sec: float = 5.0
    simulator_heartbeat_interval_sec: float = 5.0
    simulator_fault_api_port: int = 8100

    firmware_version: str = "sim-0.1.0"
    hardware_model: str = "GATEOS-VIRTUAL-S3"


@lru_cache
def get_settings() -> SimulatorSettings:
    return SimulatorSettings()
