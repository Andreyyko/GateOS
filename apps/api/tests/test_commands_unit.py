"""Command authorization / conflict unit tests (mocked MQTT)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.config import get_settings
from app.models.enums import CommandStatus
from tests.conftest import auth_headers, unique_email


def _sync_engine():
    return create_engine(get_settings().database_url_sync, pool_pre_ping=True)


def _mark_device_online(device_id: str, state: str = "CLOSED") -> None:
    eng = _sync_engine()
    with eng.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE devices
                SET connection_status = 'ONLINE',
                    last_heartbeat_at = NOW(),
                    reported_state = :state
                WHERE id = CAST(:id AS uuid)
                """
            ),
            {"id": device_id, "state": state},
        )


def _insert_inflight(org_id: str, gate_id: str, device_id: str) -> None:
    eng = _sync_engine()
    with eng.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO commands (
                    id, organization_id, gate_id, device_id, action, status,
                    issued_at, expires_at, params, gate_state_at_issue,
                    created_at, updated_at
                ) VALUES (
                    gen_random_uuid(), CAST(:org AS uuid), CAST(:gate AS uuid),
                    CAST(:device AS uuid), 'OPEN', 'EXECUTING',
                    NOW(), NOW() + interval '30 seconds', '{}'::jsonb, 'CLOSED',
                    NOW(), NOW()
                )
                """
            ),
            {"org": org_id, "gate": gate_id, "device": device_id},
        )


def _owner_ctx(client: TestClient) -> dict:
    email = unique_email("cmd")
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePass1!",
            "full_name": "Commander",
            "organization_name": f"Cmd Org {email}",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    orgs = client.get("/api/v1/organizations", headers={"Authorization": f"Bearer {token}"})
    org_id = orgs.json()[0]["id"]
    headers = auth_headers(token, org_id)

    site = client.post("/api/v1/sites", headers=headers, json={"name": "Site"})
    site_id = site.json()["id"]
    device = client.post(
        "/api/v1/devices",
        headers=headers,
        json={
            "external_id": f"dev-{uuid4().hex[:8]}",
            "name": "Dev",
            "device_type": "VIRTUAL",
        },
    )
    device_id = device.json()["id"]
    gate = client.post(
        f"/api/v1/gates?site_id={site_id}",
        headers=headers,
        json={"name": "G1", "device_id": device_id},
    )
    return {
        "headers": headers,
        "gate_id": gate.json()["id"],
        "device_id": device_id,
        "org_id": org_id,
    }


def test_open_rejected_when_device_offline(client: TestClient) -> None:
    ctx = _owner_ctx(client)
    resp = client.post(
        f"/api/v1/gates/{ctx['gate_id']}/commands",
        headers=ctx["headers"],
        json={"action": "OPEN"},
    )
    assert resp.status_code == 409


def test_idempotent_command_id(client: TestClient) -> None:
    ctx = _owner_ctx(client)
    _mark_device_online(ctx["device_id"])
    cmd_id = str(uuid4())

    mock_bridge = MagicMock()
    mock_bridge.is_connected = True
    mock_bridge.publish_command = MagicMock()

    with patch("app.services.command_service.get_mqtt_bridge", return_value=mock_bridge):
        first = client.post(
            f"/api/v1/gates/{ctx['gate_id']}/commands",
            headers=ctx["headers"],
            json={"action": "OPEN", "command_id": cmd_id},
        )
        assert first.status_code == 202, first.text
        assert first.json()["status"] == CommandStatus.PENDING.value
        second = client.post(
            f"/api/v1/gates/{ctx['gate_id']}/commands",
            headers=ctx["headers"],
            json={"action": "OPEN", "command_id": cmd_id},
        )
        assert second.status_code == 202
        assert second.json()["id"] == first.json()["id"]
        assert mock_bridge.publish_command.call_count == 1


def test_conflicting_open_while_pending(client: TestClient) -> None:
    ctx = _owner_ctx(client)
    _mark_device_online(ctx["device_id"])
    _insert_inflight(ctx["org_id"], ctx["gate_id"], ctx["device_id"])

    mock_bridge = MagicMock()
    mock_bridge.is_connected = True
    with patch("app.services.command_service.get_mqtt_bridge", return_value=mock_bridge):
        resp = client.post(
            f"/api/v1/gates/{ctx['gate_id']}/commands",
            headers=ctx["headers"],
            json={"action": "OPEN"},
        )
        assert resp.status_code == 409
