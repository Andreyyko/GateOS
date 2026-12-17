"""Consistent API error helpers."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException, status


def http_error(
    status_code: int,
    code: str,
    message: str,
    *,
    details: Any = None,
) -> HTTPException:
    body: dict[str, Any] = {"error": {"code": code, "message": message}}
    if details is not None:
        body["error"]["details"] = details
    return HTTPException(status_code=status_code, detail=body)


def unauthorized(message: str = "Not authenticated") -> HTTPException:
    return http_error(status.HTTP_401_UNAUTHORIZED, "unauthorized", message)


def forbidden(message: str = "Insufficient permissions") -> HTTPException:
    return http_error(status.HTTP_403_FORBIDDEN, "forbidden", message)


def not_found(resource: str = "Resource") -> HTTPException:
    return http_error(status.HTTP_404_NOT_FOUND, "not_found", f"{resource} not found")


def conflict(message: str) -> HTTPException:
    return http_error(status.HTTP_409_CONFLICT, "conflict", message)


def bad_request(message: str, *, details: Any = None) -> HTTPException:
    return http_error(status.HTTP_400_BAD_REQUEST, "bad_request", message, details=details)


def validation_error(message: str, *, details: Any = None) -> HTTPException:
    return http_error(
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        "validation_error",
        message,
        details=details,
    )


def too_many_requests(message: str = "Too many requests; try again later") -> HTTPException:
    return http_error(status.HTTP_429_TOO_MANY_REQUESTS, "rate_limited", message)
