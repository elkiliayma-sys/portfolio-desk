"""Small, dependency-free helpers protecting the API: rate limiting and connection counting."""
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict


class SlidingWindowLimiter:
    """Allow at most `limit` events per `window` seconds for each key (e.g. a client IP)."""

    def __init__(self, limit: int, window: float = 60.0):
        self.limit = limit
        self.window = window
        self._events: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, key: str, now: float = None) -> bool:
        """Record an event and return True if it is within the limit."""
        now = time.monotonic() if now is None else now
        with self._lock:
            q = self._events[key]
            while q and now - q[0] > self.window:
                q.popleft()                      # forget events older than the window
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


class ConnectionCounter:
    """Count concurrent connections per key and refuse more than `limit`."""

    def __init__(self, limit: int):
        self.limit = limit
        self._counts: Dict[str, int] = defaultdict(int)
        self._lock = threading.Lock()

    def acquire(self, key: str) -> bool:
        with self._lock:
            if self._counts[key] >= self.limit:
                return False
            self._counts[key] += 1
            return True

    def release(self, key: str) -> None:
        with self._lock:
            if self._counts[key] > 0:
                self._counts[key] -= 1
