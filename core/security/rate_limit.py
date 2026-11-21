"""Request limits (spec §3 API edge: rate limiting), sliding windows in this process.

Limits are in config/rules/rate_limits.yaml. With more than one API replica, keep the same keys in Redis instead.
"""

from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from core.rules import load_rule_file


@dataclass(frozen=True)
class Limit:
    requests: int
    window_seconds: int


class RateLimited(Exception):
    def __init__(self, retry_after: int) -> None:
        super().__init__("Too many requests. Please wait and try again.")
        self.retry_after = retry_after


class RateLimiter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: Limit) -> None:
        """Count one request for `key`; raise RateLimited when the window is full."""
        now = self._clock()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= limit.window_seconds:
                hits.popleft()
            if len(hits) >= limit.requests:
                raise RateLimited(max(1, math.ceil(limit.window_seconds - (now - hits[0]))))
            hits.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


@lru_cache
def limits() -> dict[str, Limit]:
    data = load_rule_file("rate_limits")
    return {name: Limit(int(spec["requests"]), int(spec["window_seconds"])) for name, spec in data["limits"].items()}


limiter = RateLimiter()
