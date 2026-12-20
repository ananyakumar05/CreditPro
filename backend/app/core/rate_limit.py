"""Basic in-memory login throttling.

Limits repeated *failed* login attempts per (client IP, email) and per client IP
within a sliding window. Successful login clears the (IP, email) counter.

Known limitation: state lives in process memory, so it resets on restart and is
not shared between multiple worker processes. Suitable for the single-process
MVP; a shared store (e.g. Redis) is needed for multi-worker deployment.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque


class LoginRateLimiter:
    def __init__(
        self,
        *,
        max_failures_per_account: int,
        max_failures_per_ip: int,
        window_seconds: int,
    ) -> None:
        self.max_failures_per_account = max_failures_per_account
        self.max_failures_per_ip = max_failures_per_ip
        self.window_seconds = window_seconds
        self._failures: dict[str, deque[float]] = {}
        self._lock = threading.Lock()

    def _prune(self, key: str, now: float) -> deque[float]:
        bucket = self._failures.setdefault(key, deque())
        while bucket and now - bucket[0] >= self.window_seconds:
            bucket.popleft()
        return bucket

    @staticmethod
    def _keys(ip: str, email: str) -> tuple[str, str]:
        return f"acct:{ip}:{email}", f"ip:{ip}"

    def retry_after_seconds(self, ip: str, email: str) -> int:
        """Return seconds until another attempt is allowed, or 0 if allowed now."""
        now = time.monotonic()
        account_key, ip_key = self._keys(ip, email)
        with self._lock:
            waits: list[float] = []
            for key, limit in (
                (account_key, self.max_failures_per_account),
                (ip_key, self.max_failures_per_ip),
            ):
                bucket = self._prune(key, now)
                if len(bucket) >= limit:
                    waits.append(self.window_seconds - (now - bucket[0]))
            return math.ceil(max(waits)) if waits else 0

    def record_failure(self, ip: str, email: str) -> None:
        now = time.monotonic()
        with self._lock:
            for key in self._keys(ip, email):
                self._prune(key, now).append(now)

    def record_success(self, ip: str, email: str) -> None:
        account_key, _ = self._keys(ip, email)
        with self._lock:
            self._failures.pop(account_key, None)

    def reset(self) -> None:
        with self._lock:
            self._failures.clear()
