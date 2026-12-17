"""Login/register rate-limit regression tests."""

from __future__ import annotations

from app.core.rate_limit import SlidingWindowLimiter, login_limiter


def test_sliding_window_blocks_after_limit() -> None:
    limiter = SlidingWindowLimiter(limit=3, window_sec=60.0)
    assert limiter.allow("a")
    assert limiter.allow("a")
    assert limiter.allow("a")
    assert not limiter.allow("a")
    assert limiter.allow("b")


def test_login_limiter_resets_for_tests() -> None:
    login_limiter.reset()
    key = "login:rate-limit-unit@example.com:test"
    for _ in range(10):
        assert login_limiter.allow(key)
    assert not login_limiter.allow(key)
    login_limiter.reset(key)
    assert login_limiter.allow(key)
