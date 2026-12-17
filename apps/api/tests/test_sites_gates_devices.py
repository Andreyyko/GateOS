"""Sites, gates, devices, and permission tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, unique_email


def _register(client: TestClient, role_label: str = "u") -> dict:
    email = unique_email(role_label)
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePass1!",
            "full_name": role_label,
            "organization_name": f"{role_label} Org {email}",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    orgs = client.get(
        "/api/v1/organizations",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )
    assert orgs.status_code == 200
    org_id = orgs.json()[0]["id"]
    return {
        "token": data["access_token"],
        "org_id": org_id,
        "email": email,
        "headers": auth_headers(data["access_token"], org_id),
    }


def test_create_site_gate_device_flow(client: TestClient) -> None:
    ctx = _register(client, "flow")
    h = ctx["headers"]

    site = client.post(
        "/api/v1/sites",
        headers=h,
        json={"name": "North Lot", "timezone": "UTC"},
    )
    assert site.status_code == 201, site.text
    site_id = site.json()["id"]

    device = client.post(
        "/api/v1/devices",
        headers=h,
        json={
            "external_id": f"sim-{unique_email('dev').split('@')[0]}",
            "name": "Controller A",
            "device_type": "VIRTUAL",
            "capabilities": ["OPEN", "CLOSE", "STOP"],
        },
    )
    assert device.status_code == 201, device.text
    device_id = device.json()["id"]
    assert device.json()["connection_status"] == "UNKNOWN"
    assert device.json()["reported_state"] == "UNKNOWN"

    gate = client.post(
        f"/api/v1/gates?site_id={site_id}",
        headers=h,
        json={"name": "Gate A", "device_id": device_id},
    )
    assert gate.status_code == 201, gate.text
    assert gate.json()["primary_device_id"] == device_id
    assert gate.json()["reported_state"] == "UNKNOWN"

    diag = client.get(f"/api/v1/devices/{device_id}/diagnostics", headers=h)
    assert diag.status_code == 200
    assert diag.json()["effective_ui_state"] == "UNKNOWN"
    assert diag.json()["heartbeat_stale"] is True


def test_guest_cannot_create_site(client: TestClient) -> None:
    owner = _register(client, "owner")
    # Invite guest
    invite = client.post(
        "/api/v1/users/members",
        headers=owner["headers"],
        json={
            "email": unique_email("guest"),
            "full_name": "Guest User",
            "password": "SecurePass1!",
            "role": "GUEST",
        },
    )
    assert invite.status_code == 201, invite.text

    login = client.post(
        "/api/v1/auth/login",
        json={"email": invite.json()["email"], "password": "SecurePass1!"},
    )
    assert login.status_code == 200
    guest_headers = auth_headers(login.json()["access_token"], owner["org_id"])

    forbidden = client.post(
        "/api/v1/sites",
        headers=guest_headers,
        json={"name": "Nope"},
    )
    assert forbidden.status_code == 403


def test_missing_org_header(client: TestClient) -> None:
    ctx = _register(client, "hdr")
    resp = client.get(
        "/api/v1/sites",
        headers={"Authorization": f"Bearer {ctx['token']}"},
    )
    assert resp.status_code == 403
