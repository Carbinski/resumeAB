"""A ceiling on judge comparisons per rolling 24 hours, across every account.

Per-account rate limits do not stop someone opening many accounts, so this is
the in-app backstop on the Jev bill. It is not a replacement for a spending
limit on the Jev account itself.
"""

from __future__ import annotations

import logging
import math
import os
import threading
import time
from collections import deque
from collections.abc import Callable, Iterable

from resume_ab.compare import CompareResult
from resume_ab.judge import Judge
from resume_ab.load import Document
from resume_ab.store import Store

log = logging.getLogger(__name__)

DAY_SECONDS = 24 * 3600
DEFAULT_DAILY_COMPARISONS = 2500
SPENT_MESSAGE = (
    "Ladder has reached its scoring limit for today. Try again in a few hours."
)


class JudgeBudgetSpent(Exception):
    def __init__(self, retry_after: int):
        super().__init__(SPENT_MESSAGE)
        self.retry_after = retry_after


def daily_comparisons(explicit: int | None = None) -> int:
    """``LADDER_DAILY_COMPARISONS``, default 2500. 0 turns the ceiling off; a bad value keeps the default."""
    if explicit is None:
        raw = os.environ.get("LADDER_DAILY_COMPARISONS", "").strip()
        if not raw:
            return DEFAULT_DAILY_COMPARISONS
        try:
            explicit = int(raw)
        except ValueError:
            return DEFAULT_DAILY_COMPARISONS
    return explicit if explicit >= 0 else DEFAULT_DAILY_COMPARISONS


class BudgetedJudge:
    """Counts each comparison (two Jev requests) and refuses once ``per_day`` ran in the last 24 hours.

    The single API process owns one window. When a store is provided, every
    attempt survives restart, even if the second request or cache write fails.
    Cached pairs never reach the judge and cost nothing.
    """

    def __init__(
        self,
        judge: Judge,
        per_day: int,
        *,
        store: Store | None = None,
        already: Iterable[float] = (),
        clock: Callable[[], float] = time.time,
    ):
        self._judge = judge
        self.per_day = per_day
        self._clock = clock
        self._store = store
        if store is not None:
            already = store.judge_attempts(clock() - DAY_SECONDS)
        self._calls: deque[float] = deque(sorted(already))
        self._lock = threading.Lock()
        self._warn_at = max(1, math.ceil(per_day * 0.8))
        self._spent_logged = False

    def used(self) -> int:
        with self._lock:
            self._prune(self._clock())
            return len(self._calls)

    def compare(
        self,
        left: Document,
        right: Document,
        role_description: str | None,
        *,
        categories: bool = False,
    ) -> CompareResult:
        with self._lock:
            now = self._clock()
            self._prune(now)
            used = len(self._calls)
            if used >= self.per_day:
                if not self._spent_logged:
                    self._spent_logged = True
                    log.warning(
                        "The daily judge budget is spent: %s comparisons in the last 24 hours. Scoring is "
                        "refused until older ones age out. LADDER_DAILY_COMPARISONS sets the ceiling.",
                        used,
                    )
                oldest = self._calls[0] if self._calls else now
                raise JudgeBudgetSpent(max(1, math.ceil(oldest + DAY_SECONDS - now)))
            self._spent_logged = False
            if self._store is not None:
                self._store.reserve_judgment(now, now - DAY_SECONDS)
            self._calls.append(now)
            if used + 1 == self._warn_at:
                log.warning(
                    "%s of %s daily judge comparisons are used.", used + 1, self.per_day
                )
        return self._judge.compare(left, right, role_description, categories=categories)

    def _prune(self, now: float) -> None:
        while self._calls and self._calls[0] <= now - DAY_SECONDS:
            self._calls.popleft()
