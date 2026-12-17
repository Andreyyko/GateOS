"""WebSocket auth smoke tests."""

from __future__ import annotations

from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from tests.conftest import auth_headers, unique_email


def test_ws_rejects_invalid_token(client: TestClient) -> None:
    with client.websocket_connect(
        "/ws?token=not-a-jwt&organization_id=00000000-0000-0000-0000-000000000001"
    ) as ws:
        try:
            ws.receive_json()
            raise AssertionError("expected disconnect for invalid token")
        except WebSocketDisconnect as exc:
            assert exc.code == 4401


def test_ws_connects_with_valid_token(client: TestClient) -> None:
    email = unique_email("ws")
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePass1!",
            "full_name": "WS User",
            "organization_name": f"WS Org {email}",
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["access_token"]
    orgs = client.get("/api/v1/organizations", headers=auth_headers(token))
    org = orgs.json()[0]["id"]

    with client.websocket_connect(f"/ws?token={token}&organization_id={org}") as ws:
        msg = ws.receive_json()
        assert msg["event"] == "connected"
        assert msg["data"]["organization_id"] == org
        ws.send_text("ping")
