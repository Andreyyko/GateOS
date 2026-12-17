"""Access code create / revoke / redeem tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, unique_email


def _register(client: TestClient) -> tuple[str, str]:
    email = unique_email("access")
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePass1!",
            "full_name": "Access Owner",
            "organization_name": f"Access Org {email}",
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    orgs = client.get("/api/v1/organizations", headers=auth_headers(token))
    assert orgs.status_code == 200
    return token, orgs.json()[0]["id"]


def test_create_list_revoke_access_code(client: TestClient) -> None:
    token, org = _register(client)
    h = auth_headers(token, org)

    created = client.post(
        "/api/v1/access/codes",
        headers=h,
        json={
            "label": "Courier",
            "pin": "424242",
            "one_time": True,
            "issue_open_on_redeem": False,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["pin"] == "424242"
    assert "pin_hash" not in body["code"]
    code_id = body["code"]["id"]

    listed = client.get("/api/v1/access/codes", headers=h)
    assert listed.status_code == 200
    assert any(c["id"] == code_id for c in listed.json()["items"])

    revoked = client.post(f"/api/v1/access/codes/{code_id}/revoke", headers=h)
    assert revoked.status_code == 200
    assert revoked.json()["is_revoked"] is True


def test_redeem_invalid_pin(client: TestClient) -> None:
    token, org = _register(client)
    h = auth_headers(token, org)
    site = client.post(
        "/api/v1/sites",
        headers=h,
        json={"name": "Site A", "timezone": "UTC"},
    )
    assert site.status_code == 201, site.text
    site_id = site.json()["id"]
    gate = client.post(
        f"/api/v1/gates?site_id={site_id}",
        headers=h,
        json={"name": "Gate A"},
    )
    assert gate.status_code == 201, gate.text
    gate_id = gate.json()["id"]

    client.post(
        "/api/v1/access/codes",
        headers=h,
        json={
            "label": "Temp",
            "pin": "111222",
            "gate_id": gate_id,
            "issue_open_on_redeem": False,
        },
    )

    bad = client.post(
        "/api/v1/access/redeem",
        headers=h,
        json={"pin": "000000", "gate_id": gate_id},
    )
    assert bad.status_code == 200
    assert bad.json()["success"] is False

    attempts = client.get("/api/v1/access/attempts", headers=h)
    assert attempts.status_code == 200
    assert attempts.json()["meta"]["total"] >= 1


def test_redeem_expired_code(client: TestClient) -> None:
    token, org = _register(client)
    h = auth_headers(token, org)
    site = client.post(
        "/api/v1/sites",
        headers=h,
        json={"name": "Site B", "timezone": "UTC"},
    )
    assert site.status_code == 201, site.text
    site_id = site.json()["id"]
    gate = client.post(
        f"/api/v1/gates?site_id={site_id}",
        headers=h,
        json={"name": "Gate B"},
    )
    assert gate.status_code == 201, gate.text
    gate_id = gate.json()["id"]
    past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    client.post(
        "/api/v1/access/codes",
        headers=h,
        json={
            "label": "Expired",
            "pin": "999888",
            "gate_id": gate_id,
            "expires_at": past,
            "issue_open_on_redeem": False,
        },
    )
    resp = client.post(
        "/api/v1/access/redeem",
        headers=h,
        json={"pin": "999888", "gate_id": gate_id},
    )
    assert resp.status_code == 200
    assert resp.json()["success"] is False
    assert "expired" in resp.json()["reason"].lower()
