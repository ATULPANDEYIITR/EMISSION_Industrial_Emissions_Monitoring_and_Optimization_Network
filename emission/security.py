"""Bounded in-process sliding-window request throttling."""
from __future__ import annotations

from collections import deque
import math
import threading
import time
from typing import Deque


class SlidingWindowRateLimiter:
    """Limit requests per client without trusting proxy-supplied headers.

    This process-local limiter is a safety control for the single-node server. It
    is not a replacement for an authenticated gateway or a shared distributed
    limiter when multiple application workers are deployed.
    """

    def __init__(
        self,
        requests_per_window: int = 120,
        window_seconds: float = 60.0,
        max_clients: int = 4096,
    ) -> None:
        if isinstance(requests_per_window, bool) or requests_per_window < 1:
            raise ValueError("requests_per_window must be a positive integer.")
        if not math.isfinite(window_seconds) or window_seconds <= 0:
            raise ValueError("window_seconds must be a finite positive number.")
        if isinstance(max_clients, bool) or max_clients < 1:
            raise ValueError("max_clients must be a positive integer.")
        self.requests_per_window = int(requests_per_window)
        self.window_seconds = float(window_seconds)
        self.max_clients = int(max_clients)
        self._events: dict[str, Deque[float]] = {}
        self._lock = threading.Lock()

    def allow(self, client_key: str, *, now: float | None = None) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds) for a client identifier."""
        if not isinstance(client_key, str) or not client_key:
            raise ValueError("client_key must be a non-empty string.")
        timestamp = time.monotonic() if now is None else float(now)
        if not math.isfinite(timestamp):
            raise ValueError("now must be finite.")
        cutoff = timestamp - self.window_seconds

        with self._lock:
            events = self._events.get(client_key)
            if events is None:
                if len(self._events) >= self.max_clients:
                    for key, history in list(self._events.items()):
                        while history and history[0] <= cutoff:
                            history.popleft()
                        if not history:
                            self._events.pop(key, None)
                    if len(self._events) >= self.max_clients:
                        return False, max(1, math.ceil(self.window_seconds))
                events = deque()
                self._events[client_key] = events

            while events and events[0] <= cutoff:
                events.popleft()

            if len(events) >= self.requests_per_window:
                retry_after = max(1, math.ceil(self.window_seconds - (timestamp - events[0])))
                return False, retry_after

            events.append(timestamp)
            return True, 0
