"""Live E2E: API → MQTT → Simulator → MQTT → DB.

Requires full Compose stack. Skips when API/simulator unreachable.
"""

from __future__ import annotations

import time
from typing import Any

import httpx
import pytest

API = "http://localhost:8000"
SIM = "http://localhost:8100"
EMAIL = "owner@gateos.example"
PASSWORD = "GateOS-Dev-Owner-1"


def _stack_up() -> bool:
    try:
        r = httpx.get(f"{API}/ready", timeout=2.0)
        s = httpx.get(f"{SIM}/health", timeout=2.0)
        if r.status_code != 200 or s.status_code != 200:
            return False
        ready = r.json()
        health = s.json()
        return ready.get("checks", {}).get("mqtt") is True and health.get("mqtt_connected") is True
    except Exception:
        return False


@pytest.fixture(scope="module")
def live() -> dict[str, Any]:
    if not _stack_up():
        pytest.skip("Live GateOS stack not available")
    # Ensure simulator is online and faults cleared
    httpx.post(f"{SIM}/faults/clear", timeout=5.0)
    httpx.post(f"{SIM}/network/reconnect", timeout=5.0)
    time.sleep(2)
    login = httpx.post(
        f"{API}/api/v1/auth/login",
        json={"email": EMAIL, "password": PASSWORD},
        timeout=10.0,
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    orgs = httpx.get(
        f"{API}/api/v1/organizations",
        headers={"Authorization": f"Bearer {token}"},
        timeout=10.0,
    )
    org_id = orgs.json()[0]["id"]
    headers = {"Authorization": f"Bearer {token}", "X-Organization-Id": org_id}
    gates = httpx.get(f"{API}/api/v1/gates", headers=headers, timeout=10.0)
    assert gates.status_code == 200
    gate = gates.json()["items"][0]
    return {"headers": headers, "gate_id": gate["id"]}


def _wait_command(headers: dict[str, str], command_id: str, timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        r = httpx.get(f"{API}/api/v1/commands/{command_id}", headers=headers, timeout=5.0)
        assert r.status_code == 200
        last = r.json()
        if last["status"] in {"COMPLETED", "FAILED", "EXPIRED"}:
            return last
        time.sleep(0.4)
    assert last is not None
    return last


def _wait_gate_state(headers: dict[str, str], gate_id: str, state: str, timeout: float = 20.0) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        r = httpx.get(f"{API}/api/v1/gates/{gate_id}", headers=headers, timeout=5.0)
        assert r.status_code == 200
        last = r.json()
        if last["reported_state"] == state:
            return last
        time.sleep(0.4)
    assert last is not None
    return last


def test_open_stop_close_flow(live: dict[str, Any]) -> None:
    headers = live["headers"]
    gate_id = live["gate_id"]

    # Ensure starting from CLOSED (close if needed)
    gate = httpx.get(f"{API}/api/v1/gates/{gate_id}", headers=headers, timeout=5.0).json()
    if gate["reported_state"] == "OPEN":
        close = httpx.post(
            f"{API}/api/v1/gates/{gate_id}/commands",
            headers=headers,
            json={"action": "CLOSE", "expires_in": 30},
            timeout=10.0,
        )
        assert close.status_code == 202, close.text
        _wait_command(headers, close.json()["id"], timeout=30)
        _wait_gate_state(headers, gate_id, "CLOSED", timeout=30)
    elif gate["reported_state"] not in {"CLOSED", "STOPPED"}:
        # reset via stop if moving
        httpx.post(
            f"{API}/api/v1/gates/{gate_id}/commands",
            headers=headers,
            json={"action": "STOP"},
            timeout=10.0,
        )
        time.sleep(1)

    open_resp = httpx.post(
        f"{API}/api/v1/gates/{gate_id}/commands",
        headers=headers,
        json={"action": "OPEN", "expires_in": 30},
        timeout=10.0,
    )
    assert open_resp.status_code == 202, open_resp.text
    open_cmd = open_resp.json()
    assert open_cmd["status"] == "PENDING"

    # While opening, STOP
    time.sleep(1.0)
    stop_resp = httpx.post(
        f"{API}/api/v1/gates/{gate_id}/commands",
        headers=headers,
        json={"action": "STOP", "expires_in": 30},
        timeout=10.0,
    )
    assert stop_resp.status_code == 202, stop_resp.text
    stop_cmd = _wait_command(headers, stop_resp.json()["id"], timeout=15)
    assert stop_cmd["status"] == "COMPLETED"

    gate_after_stop = httpx.get(
        f"{API}/api/v1/gates/{gate_id}", headers=headers, timeout=5.0
    ).json()
    assert gate_after_stop["reported_state"] == "STOPPED"
    assert 0.0 < float(gate_after_stop["position_pct"] or 0) < 100.0

    # Resume open
    open2 = httpx.post(
        f"{API}/api/v1/gates/{gate_id}/commands",
        headers=headers,
        json={"action": "OPEN", "expires_in": 30},
        timeout=10.0,
    )
    assert open2.status_code == 202, open2.text
    done = _wait_command(headers, open2.json()["id"], timeout=30)
    assert done["status"] == "COMPLETED"
    gate_open = _wait_gate_state(headers, gate_id, "OPEN", timeout=10)
    assert gate_open["position_pct"] == 100.0


def test_obstruction_while_closing(live: dict[str, Any]) -> None:
    headers = live["headers"]
    gate_id = live["gate_id"]

    # Ensure OPEN first
    gate = httpx.get(f"{API}/api/v1/gates/{gate_id}", headers=headers, timeout=5.0).json()
    if gate["reported_state"] != "OPEN":
        # Clear and open
        httpx.post(f"{SIM}/faults/clear", timeout=5.0)
        if gate["reported_state"] == "FAULT":
            httpx.post(
                f"{API}/api/v1/gates/{gate_id}/commands",
                headers=headers,
                json={"action": "RESET_FAULT"},
                timeout=10.0,
            )
            time.sleep(1)
        open_resp = httpx.post(
            f"{API}/api/v1/gates/{gate_id}/commands",
            headers=headers,
            json={"action": "OPEN", "expires_in": 30},
            timeout=10.0,
        )
        if open_resp.status_code == 202:
            _wait_command(headers, open_resp.json()["id"], timeout=30)
            _wait_gate_state(headers, gate_id, "OPEN", timeout=15)

    close_resp = httpx.post(
        f"{API}/api/v1/gates/{gate_id}/commands",
        headers=headers,
        json={"action": "CLOSE", "expires_in": 30},
        timeout=10.0,
    )
    assert close_resp.status_code == 202, close_resp.text
    time.sleep(0.8)
    # Inject obstruction via simulator control API (also exercised via /faults command)
    fault = httpx.post(f"{SIM}/faults", json={"fault": "OBSTRUCTION"}, timeout=5.0)
    assert fault.status_code == 200, fault.text

    close_cmd = _wait_command(headers, close_resp.json()["id"], timeout=20)
    assert close_cmd["status"] == "FAILED"
    assert "obstruction" in (close_cmd.get("message") or "").lower()

    events = httpx.get(
        f"{API}/api/v1/events",
        headers=headers,
        params={"gate_id": gate_id, "page_size": 20},
        timeout=10.0,
    )
    assert events.status_code == 200
    types = {e["event_type"] for e in events.json()["items"]}
    assert "OBSTRUCTION_DETECTED" in types

    # cleanup
    httpx.post(f"{SIM}/faults/clear", timeout=5.0)


def test_invalid_command_rejected(live: dict[str, Any]) -> None:
    headers = live["headers"]
    gate_id = live["gate_id"]
    httpx.post(f"{SIM}/faults/clear", timeout=5.0)
    # Force closed via simulator path if possible
    gate = httpx.get(f"{API}/api/v1/gates/{gate_id}", headers=headers, timeout=5.0).json()
    if gate["reported_state"] == "CLOSED":
        resp = httpx.post(
            f"{API}/api/v1/gates/{gate_id}/commands",
            headers=headers,
            json={"action": "CLOSE"},
            timeout=10.0,
        )
        assert resp.status_code == 409
