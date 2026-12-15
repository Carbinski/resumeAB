"""Bounded, in-process FIFO for placements. Memberships survive a restart."""

from __future__ import annotations

import os
import threading
import time
from collections import OrderedDict
from collections.abc import Callable

_DEFAULT_PLACEMENT_LIMIT = 2
_MAX_PLACEMENT_LIMIT = 32
_Key = tuple[str, str]


def placement_limit(explicit: int | None = None) -> int:
    """How many placement threads may call the judge at once.

    ``LADDER_MAX_PLACEMENTS`` overrides the default of 2. A blank value, a
    non-integer, or a number below 1 keeps that default. A number above 32
    stays at 32, so a bad env file cannot stall every rating or open one
    thread per résumé.
    """
    if explicit is None:
        raw = os.environ.get("LADDER_MAX_PLACEMENTS", "").strip()
        if not raw:
            return _DEFAULT_PLACEMENT_LIMIT
        try:
            explicit = int(raw)
        except ValueError:
            return _DEFAULT_PLACEMENT_LIMIT
    if explicit < 1:
        return _DEFAULT_PLACEMENT_LIMIT
    if explicit > _MAX_PLACEMENT_LIMIT:
        return _MAX_PLACEMENT_LIMIT
    return explicit


class PlacementQueue:
    """Run each (résumé, pool) once at a time, passing its original enqueue time."""

    def __init__(
        self,
        run: Callable[[str, str, float], None],
        *,
        limit: int | None = None,
        sync: bool = False,
    ) -> None:
        self._run = run
        self._limit = placement_limit(limit)
        self._sync = sync
        self._lock = threading.Lock()
        self._inflight: set[_Key] = set()
        self._pending: OrderedDict[_Key, float] = OrderedDict()

    def spawn(self, resume_id: str, pool_id: str) -> None:
        key = (resume_id, pool_id)
        with self._lock:
            if key in self._inflight or key in self._pending:
                return
            queued_at = time.perf_counter()
            if len(self._inflight) >= self._limit:
                self._pending[key] = queued_at
                return
            self._inflight.add(key)
        self._start(key, queued_at)

    def _start(self, key: _Key, queued_at: float) -> None:
        if self._sync:
            self._execute(key, queued_at)
        else:
            threading.Thread(
                target=self._execute,
                args=(key, queued_at),
                name=f"place-{key[0][:8]}",
                daemon=True,
            ).start()

    def _execute(self, key: _Key, queued_at: float) -> None:
        try:
            self._run(*key, queued_at)
        finally:
            self._release(key)

    def _release(self, key: _Key) -> None:
        with self._lock:
            self._inflight.remove(key)
            if not self._pending:
                return
            # Reserve the slot before unlocking so a new arrival cannot jump the queue.
            next_key, queued_at = self._pending.popitem(last=False)
            self._inflight.add(next_key)
        self._start(next_key, queued_at)
