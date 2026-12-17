"""Simple in-process rate limiting (single API replica).

Not a substitute for edge/WAF limits in multi-replica production.
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    """Allow at most `limit` events per `window_sec` for a given key."""

    def __init__(self, *, limit: int, window_sec: float) -> None:
        self.limit = limit
        self.window_sec = window_sec
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_sec
        with self._lock:
            q = self._events[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True

    def reset(self, key: str | None = None) -> None:
        with self._lock:
            if key is None:
                self._events.clear()
            else:
                self._events.pop(key, None)


# Login: 10 attempts / minute per email+IP (failed or successful counted).
login_limiter = SlidingWindowLimiter(limit=10, window_sec=60.0)

# Register: 20 / minute per client key (stricter edge limits still recommended).
register_limiter = SlidingWindowLimiter(limit=20, window_sec=60.0)
