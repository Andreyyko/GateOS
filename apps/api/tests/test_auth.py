"""Authentication and registration tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import unique_email


def test_register_login_me(client: TestClient) -> None:
    email = unique_email("owner")
    register = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePass1!",
            "full_name": "Owner One",
            "organization_name": f"Org {email}",
        },
    )
    assert register.status_code == 201, register.text
    body = register.json()
    assert "access_token" in body
    assert body["user"]["email"] == email

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "SecurePass1!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == email


def test_register_duplicate_email(client: TestClient) -> None:
    email = unique_email("dup")
    payload = {
        "email": email,
        "password": "SecurePass1!",
        "full_name": "Dup",
        "organization_name": "Dup Org",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    again = client.post("/api/v1/auth/register", json=payload)
    assert again.status_code == 409


def test_login_invalid_password(client: TestClient) -> None:
    email = unique_email("badpw")
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePass1!",
            "full_name": "X",
            "organization_name": "X Org",
        },
    )
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "wrong-password"},
    )
    assert resp.status_code == 401


def test_login_rate_limited(client: TestClient, monkeypatch) -> None:
    """ENVIRONMENT=test disables limits by default; force-enable to assert 429."""
    from app.api.routes import auth as auth_routes
    from app.core.rate_limit import SlidingWindowLimiter

    monkeypatch.setattr(auth_routes, "login_limiter", SlidingWindowLimiter(limit=3, window_sec=60.0))
    monkeypatch.setattr(auth_routes, "_rate_limit_enabled", lambda: True)

    email = unique_email("ratelimit")
    client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePass1!",
            "full_name": "RL",
            "organization_name": "RL Org",
        },
    )
    statuses = [
        client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "wrong-password"},
        ).status_code
        for _ in range(5)
    ]
    assert statuses.count(401) >= 3
    assert 429 in statuses


def test_password_not_returned(client: TestClient) -> None:
    email = unique_email("nopw")
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "SecurePass1!",
            "full_name": "X",
            "organization_name": "X Org",
        },
    )
    assert "password" not in resp.text.lower() or "hashed_password" not in resp.text
    assert "hashed_password" not in resp.json().get("user", {})
