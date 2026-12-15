"""First-party counts for the site.

Rows are event names plus short labels (a discipline, a section, a status).
They never store résumé text, file names, emails, passwords, search queries,
or session tokens. Deleting an account deletes the rows tied to it. The
summary is counts, not unique people.

Read them on the machine with ``python -m resume_ab.analytics``, or from
``GET /analytics`` when ``LADDER_ANALYTICS_TOKEN`` is set. The API listens on
loopback, and the site proxy does not forward an Authorization header.
"""

from __future__ import annotations

import argparse
import json
import logging
import math
import os
import sqlite3
import sys
import threading
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

from resume_ab.cohort import FIELD_IDS

log = logging.getLogger("resume_ab")

BOOL = "bool"
INT = "int"
SECTIONS = frozenset({"top", "account", "how", "rating", "people", "lab"})
SOURCE_TYPES = frozenset({"plain", "pdf", "docx", "latex"})
POOLS = frozenset({*FIELD_IDS, "overall"})
STATUSES = frozenset({"placing", "provisional", "rated", "error", "missing"})
REASONS = frozenset({"budget", "judge", "missing"})
SCOPES = frozenset({*FIELD_IDS, "overall", "jd"})
JUDGE_KINDS = frozenset({"compare", "placement", "category", "budget"})
CONNECT_ACTIONS = frozenset({"request", "accept", "decline", "remove"})
# The browser may report only these. Product actions are recorded by the API.
CLIENT_EVENTS = frozenset({"page.view", "section.view"})
_AGE_CAP = 86_400_000
_REFITS: ContextVar[list[float] | None] = ContextVar("refits", default=None)
_PLACEMENT_TIMINGS = {
    "age_ms": "medianAgeMs",
    "queue_ms": "medianQueueMs",
    "execution_ms": "medianExecutionMs",
    "refit_ms": "medianRefitMs",
}
_GROUP_KEYS = frozenset(
    {
        "section",
        "discipline",
        "source",
        "status",
        "pool",
        "kind",
        "action",
        "cached",
    }
)

# Each event lists the only keys it may carry. Missing keys are allowed.
EVENT_PROPS: dict[str, dict[str, object]] = {
    "page.view": {},
    "section.view": {"section": SECTIONS},
    "auth.signup": {"discipline": frozenset(FIELD_IDS)},
    "auth.login": {},
    "auth.login_failed": {},
    "auth.logout": {},
    "account.update": {"discipline": frozenset(FIELD_IDS)},
    "account.delete": {},
    "scores.visibility": {"public": BOOL},
    "resume.upload": {"source": SOURCE_TYPES, "draft": BOOL, "stored": BOOL},
    "resume.publish": {},
    "resume.delete": {},
    "resume.rate": {"field": POOLS},
    "compare": {"scope": SCOPES, "cached": BOOL},
    "placement.finished": {
        "pool": POOLS,
        "status": STATUSES,
        "matches": INT,
        **dict.fromkeys(_PLACEMENT_TIMINGS, INT),
        "refit_count": INT,
        "reason": REASONS,
    },
    "judge.error": {"kind": JUDGE_KINDS},
    "people.search": {"results": INT},
    "people.connect": {"action": CONNECT_ACTIONS},
    "request.slow": {"age_ms": INT},
}

NOTE = (
    "Counts of events, not unique people. "
    "Events omit résumé text, file names, emails, and search queries."
)


def configure_process_logging() -> None:
    """Show info lines from this process. Tests leave logging to pytest."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    logger = logging.getLogger("resume_ab")
    logger.setLevel(logging.INFO)
    logging.getLogger("resume_ab.access").setLevel(logging.INFO)
    if any(getattr(handler, "_ladder", False) for handler in logger.handlers):
        return
    handler = logging.StreamHandler()
    handler._ladder = True  # type: ignore[attr-defined]
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)


def analytics_token_from_env() -> str | None:
    """The bearer token for ``GET /analytics``. Short values are ignored."""
    raw = os.environ.get("LADDER_ANALYTICS_TOKEN", "").strip()
    if not raw:
        return None
    if len(raw) < 16:
        log.warning(
            "LADDER_ANALYTICS_TOKEN is shorter than 16 characters, so GET /analytics stays off."
        )
        return None
    return raw


def duration_ms(seconds: float) -> int:
    return min(_AGE_CAP, max(0, round(seconds * 1000)))


@contextmanager
def collect_refits() -> Iterator[list[float]]:
    """Keep timings local to one placement, without an event write per match."""
    durations: list[float] = []
    token = _REFITS.set(durations)
    try:
        yield durations
    finally:
        _REFITS.reset(token)


@contextmanager
def measure_refit() -> Iterator[None]:
    durations = _REFITS.get()
    started = time.perf_counter()
    try:
        yield
    finally:
        if durations is not None:
            durations.append(time.perf_counter() - started)


def track(
    store: object, name: str, *, user_id: str | None = None, **props: object
) -> None:
    """Record one event. A bad name or a full disk must not fail the request that caused it."""
    try:
        cleaned = clean_props(name, props)
        store.record_event(name, user_id=user_id, props=cleaned)  # type: ignore[attr-defined]
    except Exception:
        log.warning("analytics write failed for %s", name)


def clean_props(name: str, raw: dict[str, object]) -> dict[str, object]:
    spec = EVENT_PROPS.get(name)
    if spec is None:
        raise ValueError(name)
    cleaned: dict[str, object] = {}
    for key, value in raw.items():
        rule = spec.get(key)
        if rule is None:
            raise ValueError(key)
        cleaned[key] = _clean_value(rule, value)
    return cleaned


def _clean_value(rule: object, value: object) -> object:
    if rule == BOOL:
        if type(value) is not bool:
            raise ValueError("bool")
        return value
    if rule == INT:
        if type(value) is not int or isinstance(value, bool):
            raise ValueError("int")
        if value < 0 or value > _AGE_CAP:
            raise ValueError("int")
        return value
    if isinstance(rule, frozenset):
        if not isinstance(value, str) or value not in rule:
            raise ValueError("label")
        return value
    raise ValueError("rule")


def clamp_days(days: int) -> int:
    if days < 1:
        return 1
    if days > 90:
        return 90
    return days


def summarize(conn: sqlite3.Connection, *, days: int) -> dict:
    """Aggregate ``events`` over the last ``days`` days. Safe when the table is absent."""
    days = clamp_days(days)
    since_dt = datetime.now(timezone.utc) - timedelta(days=days)
    since = since_dt.isoformat()
    empty = not _has_events(conn)
    totals = {} if empty else _totals(conn, since)
    placements = {
        "byStatus": {}
        if empty
        else _grouped(conn, since, "placement.finished", "status"),
        "byPool": {} if empty else _grouped(conn, since, "placement.finished", "pool"),
        **(
            dict.fromkeys(_PLACEMENT_TIMINGS.values())
            if empty
            else _timings(conn, since, "placement.finished", _PLACEMENT_TIMINGS)
        ),
    }
    slow_count = 0 if empty else totals.get("request.slow", 0)
    return {
        "days": days,
        "since": since,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "note": NOTE,
        "totals": totals,
        "sections": {} if empty else _grouped(conn, since, "section.view", "section"),
        "signupsByDiscipline": {}
        if empty
        else _grouped(conn, since, "auth.signup", "discipline"),
        "uploadsBySource": {}
        if empty
        else _grouped(conn, since, "resume.upload", "source"),
        "placements": placements,
        "compares": {"cached": 0, "judged": 0}
        if empty
        else _compare_counts(conn, since),
        "connections": {}
        if empty
        else _grouped(conn, since, "people.connect", "action"),
        "judgeErrors": {} if empty else _grouped(conn, since, "judge.error", "kind"),
        "slowVersionReads": {
            "count": slow_count,
            **(
                {"medianAgeMs": None}
                if empty
                else _timings(conn, since, "request.slow", {"age_ms": "medianAgeMs"})
            ),
        },
    }


def _has_events(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'events'"
    ).fetchone()
    return row is not None


def _totals(conn: sqlite3.Connection, since: str) -> dict[str, int]:
    rows = conn.execute(
        "SELECT name, COUNT(*) AS n FROM events WHERE at >= ? GROUP BY name ORDER BY name",
        (since,),
    ).fetchall()
    return {str(row["name"]): int(row["n"]) for row in rows}


def _grouped(
    conn: sqlite3.Connection, since: str, name: str, key: str
) -> dict[str, int]:
    if key not in _GROUP_KEYS:
        raise ValueError(key)
    column = f"json_extract(props, '$.{key}')"
    rows = conn.execute(
        f"""
        SELECT {column} AS label, COUNT(*) AS n
        FROM events
        WHERE name = ? AND at >= ? AND {column} IS NOT NULL
        GROUP BY label
        ORDER BY label
        """,
        (name, since),
    ).fetchall()
    return {str(row["label"]): int(row["n"]) for row in rows}


def _compare_counts(conn: sqlite3.Connection, since: str) -> dict[str, int]:
    cached = judged = 0
    for label, count in _grouped(conn, since, "compare", "cached").items():
        if label in {"1", "true"}:
            cached += count
        else:
            judged += count
    return {"cached": cached, "judged": judged}


def _timings(
    conn: sqlite3.Connection, since: str, name: str, keys: dict[str, str]
) -> dict[str, int | None]:
    """Read all durations in one scan. Older events lack the new timings."""
    columns = ", ".join("CAST(json_extract(props, ?) AS INTEGER)" for _ in keys)
    rows = conn.execute(
        f"SELECT {columns} FROM events WHERE name = ? AND at >= ?",
        (*(f"$.{key}" for key in keys), name, since),
    )
    samples: dict[str, list[int]] = {label: [] for label in keys.values()}
    for row in rows:
        for label, value in zip(keys.values(), row):
            if value is not None:
                samples[label].append(value)
    return {
        label: round(median(values)) if values else None
        for label, values in samples.items()
    }


class _Route:
    __slots__ = ("count", "errors", "total_ms", "max_ms")

    def __init__(self) -> None:
        self.count = 0
        self.errors = 0
        self.total_ms = 0.0
        self.max_ms = 0.0


class RequestStats:
    """In-memory timings for this process. They reset on restart; the log lines do not."""

    def __init__(self, *, max_routes: int = 64, slow_gap_seconds: float = 60) -> None:
        self._lock = threading.Lock()
        self._routes: dict[tuple[str, str], _Route] = {}
        self._version_reads: deque[float] = deque(maxlen=1024)
        self._max_routes = max_routes
        self._slow_gap = slow_gap_seconds
        # None means no sample yet. Zero would look like a sample at boot, and
        # a fresh process whose monotonic clock is still under the gap would
        # drop the first slow read.
        self._slow_at: float | None = None

    def record(self, method: str, path: str, status: int, elapsed_ms: float) -> None:
        key = (method, path)
        with self._lock:
            row = self._routes.get(key)
            if row is None:
                if len(self._routes) >= self._max_routes:
                    return
                row = _Route()
                self._routes[key] = row
            row.count += 1
            if status >= 400:
                row.errors += 1
            row.total_ms += elapsed_ms
            if elapsed_ms > row.max_ms:
                row.max_ms = elapsed_ms
            if key == ("GET", "/versions"):
                self._version_reads.append(elapsed_ms)

    def take_slow_sample(self, now: float | None = None) -> bool:
        """True at most once per gap, so a slow poll loop cannot fill the event table."""
        moment = time.monotonic() if now is None else now
        with self._lock:
            if self._slow_at is not None and moment - self._slow_at < self._slow_gap:
                return False
            self._slow_at = moment
            return True

    def snapshot(self) -> list[dict]:
        with self._lock:
            version_reads = sorted(self._version_reads)
            items = [
                {
                    "method": method,
                    "path": path,
                    "count": row.count,
                    "errors": row.errors,
                    "avgMs": round(row.total_ms / row.count) if row.count else 0,
                    "maxMs": round(row.max_ms),
                }
                for (method, path), row in self._routes.items()
            ]
        for item in items:
            if item["method"] == "GET" and item["path"] == "/versions":
                # Nearest rank over recent reads, not just sampled slow requests.
                item["p95Samples"] = len(version_reads)
                rank = math.ceil(0.95 * len(version_reads))
                item["p95Ms"] = round(version_reads[rank - 1], 2)
        items.sort(
            key=lambda item: (
                -int(item["count"]),
                str(item["path"]),
                str(item["method"]),
            )
        )
        return items


def _load_dotenv(path: Path = Path(".env")) -> None:
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def main(argv: list[str] | None = None) -> None:
    _load_dotenv()
    parser = argparse.ArgumentParser(
        description="Summarize first-party Ladder analytics."
    )
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args(argv)
    data = Path(os.environ.get("LADDER_DATA", "data"))
    database = data / "ladder.db"
    if not database.is_file():
        print(f"No database at {database}.", file=sys.stderr)
        raise SystemExit(1)
    conn = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        summary = summarize(conn, days=args.days)
    finally:
        conn.close()
    json.dump(summary, sys.stdout, indent=2)
    sys.stdout.write("\n")
    print(
        "Request timings since this API process started are on GET /analytics.",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
