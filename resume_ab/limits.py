"""Sliding-window request limits for one API process.

The API runs as a single process, so counts live in memory and reset on
restart. They stop password guessing and keep one account from spending the
judge budget; they are not a substitute for an edge rate limit.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    name: str
    limit: int
    window_seconds: float


# Students often share one campus address, so per-address limits stay loose.
LOGIN_PER_ADDRESS = Rule("login-address", 30, 5 * 60)
LOGIN_FAILURES_PER_EMAIL = Rule("login-email", 10, 15 * 60)
SIGNUP_PER_ADDRESS = Rule("signup-address", 10, 60 * 60)
# Each of these can start judge calls.
UPLOADS_PER_USER = Rule("upload", 30, 60 * 60)
COMPARES_PER_USER = Rule("compare", 60, 60 * 60)
DISCIPLINE_RATINGS_PER_USER = Rule("discipline", 30, 60 * 60)
# Chart loads ask for missing company scores. Cache hits do not count.
PRESTIGE_PER_USER = Rule("prestige-user", 30, 60 * 60)
PRESTIGE_GLOBAL = Rule("prestige-global", 400, 60 * 60)
# Page and section beacons. A shared campus address can open the page many times;
# the global cap is what stops one process from filling the event table.
EVENTS_PER_ADDRESS = Rule("events", 2000, 10 * 60)
EVENTS_GLOBAL = Rule("events-global", 20_000, 60 * 60)


class RateLimiter:
    def __init__(
        self,
        *,
        enabled: bool = True,
        clock: Callable[[], float] = time.monotonic,
        max_keys: int = 100_000,
    ):
        self.enabled = enabled
        self._clock = clock
        self._max_keys = max_keys
        self._hits: dict[tuple[str, str], deque[float]] = {}
        self._lock = threading.Lock()

    def retry_after(self, rule: Rule, key: str) -> int | None:
        """Seconds until ``key`` may try again, or None when it is under the limit. Records nothing."""
        if not self.enabled:
            return None
        now = self._clock()
        with self._lock:
            return self._wait(rule, self._current(rule, key, now), now)

    def hit(self, rule: Rule, key: str) -> int | None:
        """Count one attempt. Returns the wait in seconds instead when ``key`` is already at the limit."""
        if not self.enabled:
            return None
        now = self._clock()
        with self._lock:
            hits = self._current(rule, key, now)
            wait = self._wait(rule, hits, now)
            if wait is None:
                self._record(rule, key, hits, now)
            return wait

    def record(self, rule: Rule, key: str) -> None:
        """Count one attempt even past the limit, such as a failed password."""
        if not self.enabled:
            return
        now = self._clock()
        with self._lock:
            self._record(rule, key, self._current(rule, key, now), now)

    def _current(self, rule: Rule, key: str, now: float) -> deque[float]:
        hits = self._hits.get((rule.name, key))
        if hits is None:
            return deque()
        while hits and hits[0] <= now - rule.window_seconds:
            hits.popleft()
        return hits

    @staticmethod
    def _wait(rule: Rule, hits: deque[float], now: float) -> int | None:
        if len(hits) < rule.limit:
            return None
        return max(1, math.ceil(hits[0] + rule.window_seconds - now))

    def _record(self, rule: Rule, key: str, hits: deque[float], now: float) -> None:
        hits.append(now)
        bucket = (rule.name, key)
        # Reinserting keeps the dict in least-recently-hit order for eviction.
        self._hits.pop(bucket, None)
        self._hits[bucket] = hits
        if len(self._hits) > self._max_keys:
            # A flood of new keys makes the limiter forget the quietest ones
            # instead of growing without bound.
            for stale in list(self._hits)[: len(self._hits) - self._max_keys // 2]:
                del self._hits[stale]
