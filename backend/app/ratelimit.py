"""Small in-process sliding-window rate limiter (adequate for a single-process prototype)."""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from .errors import AppError


class SlidingWindowLimiter:
    def __init__(self, max_events: int, window_seconds: int, label: str = "requests"):
        self.max_events = max_events
        self.window = window_seconds
        self.label = label
        self._events: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str) -> None:
        """Record one event for `key`, or raise 429 if the window is full."""
        now = time.monotonic()
        with self._lock:
            q = self._events[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.max_events:
                retry = max(1, int(self.window - (now - q[0])))
                raise AppError(429, "rate_limited",
                               f"Too many {self.label}. Try again in {retry} seconds.",
                               headers={"Retry-After": str(retry)})
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._events.clear()
