"""API test fixtures — prefer DATABASE_URL from environment (Compose)."""

from __future__ import annotations

import os
import uuid
from collections.abc import AsyncGenerator, Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Ensure settings pick up compose-friendly defaults when running in-container
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://gateos:gateos_dev_password_change_me@postgres:5432/gateos",
)
os.environ.setdefault(
    "DATABASE_URL_SYNC",
    "postgresql://gateos:gateos_dev_password_change_me@postgres:5432/gateos",
)
os.environ.setdefault("SECRET_KEY", "test-secret-key-phase3")
os.environ["ENVIRONMENT"] = "test"
os.environ["MQTT_ENABLED"] = "false"

from app.core.config import get_settings  # noqa: E402
from app.db.session import reset_engine  # noqa: E402
from app.main import create_app  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    reset_engine()
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as c:
        yield c
    reset_engine()


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    Session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with Session() as session:
        yield session
    await engine.dispose()


def unique_email(prefix: str = "user") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}@example.com"


def auth_headers(token: str, org_id: str | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}"}
    if org_id:
        headers["X-Organization-Id"] = org_id
    return headers
