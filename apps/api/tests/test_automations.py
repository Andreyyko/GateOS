"""Automation CRUD and safety helpers."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.models.device import Device
from app.models.enums import ConnectionStatus, GateState
from app.services.automation_engine import sensors_clear_for_close
from tests.conftest import auth_headers, unique_email


def _register(client: TestClient) -> tuple[str, str, str]:
    email = unique_email("auto")
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePass1!",
            "full_name": "Auto Owner",
            "organization_name": f"Auto Org {email}",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    orgs = client.get("/api/v1/organizations", headers=auth_headers(token))
    org = orgs.json()[0]["id"]
    h = auth_headers(token, org)
    site = client.post(
        "/api/v1/sites",
        headers=h,
        json={"name": "Main", "timezone": "UTC"},
    )
    assert site.status_code == 201, site.text
    site_id = site.json()["id"]
    gate = client.post(
        f"/api/v1/gates?site_id={site_id}",
        headers=h,
        json={"name": "Front"},
    )
    assert gate.status_code == 201, gate.text
    return token, org, gate.json()["id"]


def test_create_list_toggle_automation(client: TestClient) -> None:
    token, org, gate_id = _register(client)
    h = auth_headers(token, org)

    created = client.post(
        "/api/v1/automations",
        headers=h,
        json={
            "name": "Auto-close after open",
            "description": "Close when open too long and sensors clear",
            "enabled": True,
            "conditions": {
                "all": [
                    {"type": "gate_state", "gate_id": gate_id, "equals": "OPEN"},
                    {"type": "open_duration_sec", "gate_id": gate_id, "gte": 30},
                    {"type": "sensors_clear_for_close", "gate_id": gate_id},
                ]
            },
            "actions": [
                {"type": "issue_command", "gate_id": gate_id, "action": "CLOSE"},
                {
                    "type": "record_event",
                    "event_type": "AUTO_CLOSE_TRIGGERED",
                    "severity": "INFO",
                    "message": "Automation requested CLOSE",
                    "gate_id": gate_id,
                },
            ],
        },
    )
    assert created.status_code == 201, created.text
    auto_id = created.json()["id"]

    listed = client.get("/api/v1/automations", headers=h)
    assert listed.status_code == 200
    assert any(a["id"] == auto_id for a in listed.json()["items"])

    patched = client.patch(
        f"/api/v1/automations/{auto_id}",
        headers=h,
        json={"enabled": False},
    )
    assert patched.status_code == 200
    assert patched.json()["enabled"] is False

    executions = client.get("/api/v1/automations/executions", headers=h)
    assert executions.status_code == 200


def test_rejects_unsafe_action(client: TestClient) -> None:
    token, org, gate_id = _register(client)
    h = auth_headers(token, org)
    bad = client.post(
        "/api/v1/automations",
        headers=h,
        json={
            "name": "Bad",
            "conditions": {"all": [{"type": "gate_state", "gate_id": gate_id, "equals": "OPEN"}]},
            "actions": [{"type": "issue_command", "gate_id": gate_id, "action": "INJECT_FAULT"}],
        },
    )
    assert bad.status_code == 422


def test_sensors_clear_for_close_requires_explicit_signals() -> None:
    device = Device(
        organization_id=__import__("uuid").uuid4(),
        external_id="x",
        name="n",
        connection_status=ConnectionStatus.ONLINE,
        reported_state=GateState.OPEN,
        last_heartbeat_at=datetime.now(timezone.utc),
        last_communication_at=datetime.now(timezone.utc),
        last_telemetry={"timestamp": datetime.now(timezone.utc).isoformat()},
    )
    ok, reason = sensors_clear_for_close(device)
    assert ok is False
    assert reason == "sensors_missing"

    device.last_telemetry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sensors": {
            "power_ok": True,
            "obstruction": False,
            "photoelectric": False,
        },
    }
    ok, reason = sensors_clear_for_close(device)
    assert ok is True
    assert reason == "ok"

    device.last_telemetry["sensors"]["obstruction"] = True
    ok, reason = sensors_clear_for_close(device)
    assert ok is False
    assert reason == "obstruction"
