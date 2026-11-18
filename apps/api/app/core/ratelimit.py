"""Small in-process sliding-window rate limiter (NFR-01, NFR-04).

Good enough for one API instance (Render free tier runs one). With several instances the
limits apply per instance; swap the store for Redis then. Keys are hashed-free plain strings
(e.g. ``login:ip:1.2.3.4``) and never logged.
"""

import threading
import time
from collections import deque

from fastapi import Request

from app.core.config import get_settings
from app.core.errors import RateLimited

MAX_KEYS = 50_000


class RateLimiter:
    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        """Record one hit for ``key``; raise RateLimited when over ``limit`` per window."""
        if not get_settings().rate_limit_enabled:
            return
        now = time.monotonic()
        with self._lock:
            q = self._hits.get(key)
            if q is None:
                if len(self._hits) >= MAX_KEYS:
                    self._prune(now)
                q = self._hits[key] = deque()
            while q and q[0] <= now - window_seconds:
                q.popleft()
            if len(q) >= limit:
                raise RateLimited(max(1, int(q[0] + window_seconds - now) + 1))
            q.append(now)

    def _prune(self, now: float, horizon: int = 3600) -> None:
        for k in [k for k, q in self._hits.items() if not q or q[-1] <= now - horizon]:
            del self._hits[k]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
