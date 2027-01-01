"""SQLite accounts, résumé versions, and match results.

Résumé text lives in the row only so the judge can run. The match table stores
hashes and probabilities. Deleting an account wipes the text and keeps the
hashes so other ratings still stand.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import uuid
from collections.abc import Iterator
from concurrent.futures import Future
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

from resume_ab.analytics import measure_refit, summarize
from resume_ab.anchors import all_anchors
from resume_ab.cohort import FIELD_IDS, OVERALL_POOL, field_pool
from resume_ab.load import SUPPORTED_SUFFIXES, content_sha256
from resume_ab.rating import fit_elo
from resume_ab.redact import redact
from resume_ab.schedule import Candidate

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    name_on_resume TEXT NOT NULL,
    level TEXT NOT NULL,
    industry TEXT NOT NULL,
    company TEXT,
    school TEXT,
    focus TEXT NOT NULL DEFAULT '',
    discipline TEXT NOT NULL DEFAULT '',
    scores_public INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    deleted_at TEXT
);

CREATE TABLE IF NOT EXISTS connections (
    user_low TEXT NOT NULL,
    user_high TEXT NOT NULL,
    requester_id TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (user_low, user_high)
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS resumes (
    id TEXT PRIMARY KEY,
    user_id TEXT,
    is_synthetic INTEGER NOT NULL DEFAULT 0,
    anchor_slot INTEGER,
    anchor_level TEXT,
    level TEXT,
    discipline TEXT,
    industry TEXT,
    company TEXT,
    file_name TEXT,
    label TEXT,
    note TEXT NOT NULL DEFAULT '',
    source_type TEXT,
    content_sha256 TEXT NOT NULL,
    redacted_text TEXT,
    -- Unused. Uploaded files are not kept; older databases are cleared on open.
    file_path TEXT,
    published INTEGER NOT NULL DEFAULT 0,
    purged INTEGER NOT NULL DEFAULT 0,
    tombstoned INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memberships (
    resume_id TEXT NOT NULL,
    pool_id TEXT NOT NULL,
    elo REAL NOT NULL DEFAULT 1000,
    match_count INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    error TEXT,
    PRIMARY KEY (resume_id, pool_id)
);

CREATE TABLE IF NOT EXISTS matches (
    id TEXT PRIMARY KEY,
    pool_id TEXT NOT NULL,
    left_id TEXT NOT NULL,
    right_id TEXT NOT NULL,
    left_sha TEXT NOT NULL,
    right_sha TEXT NOT NULL,
    p_left REAL NOT NULL,
    model TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (pool_id, left_id, right_id)
);

CREATE TABLE IF NOT EXISTS category_scores (
    resume_id TEXT NOT NULL,
    category_id TEXT NOT NULL,
    elo REAL NOT NULL,
    PRIMARY KEY (resume_id, category_id)
);

CREATE TABLE IF NOT EXISTS comparisons (
    pool_key TEXT NOT NULL,
    left_sha TEXT NOT NULL,
    right_sha TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (pool_key, left_sha, right_sha)
);

-- Counts and short labels only. Résumé text, file names, emails, and queries stay out.
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    name TEXT NOT NULL,
    user_id TEXT,
    props TEXT NOT NULL
);
"""

# Run after the migrations so every column and constraint they name exists.
INDEXES = """
CREATE INDEX IF NOT EXISTS sessions_user ON sessions (user_id);
CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions (expires_at);
CREATE INDEX IF NOT EXISTS resumes_user ON resumes (user_id, content_sha256);
CREATE INDEX IF NOT EXISTS memberships_pool ON memberships (pool_id);
CREATE INDEX IF NOT EXISTS matches_left ON matches (pool_id, left_id);
CREATE INDEX IF NOT EXISTS matches_right ON matches (pool_id, right_id);
CREATE INDEX IF NOT EXISTS comparisons_created ON comparisons (created_at);
CREATE INDEX IF NOT EXISTS events_at ON events (at);
CREATE INDEX IF NOT EXISTS events_user ON events (user_id);
CREATE INDEX IF NOT EXISTS events_name_at ON events (name, at);
"""

_MATCHES_BY_ID = """
CREATE TABLE matches_by_id (
    id TEXT PRIMARY KEY,
    pool_id TEXT NOT NULL,
    left_id TEXT NOT NULL,
    right_id TEXT NOT NULL,
    left_sha TEXT NOT NULL,
    right_sha TEXT NOT NULL,
    p_left REAL NOT NULL,
    model TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (pool_id, left_id, right_id)
);
INSERT INTO matches_by_id SELECT id, pool_id, left_id, right_id, left_sha, right_sha, p_left, model, created_at
FROM matches;
DROP TABLE matches;
ALTER TABLE matches_by_id RENAME TO matches;
"""


_LABEL_LIMIT = 80
_NOTE_LIMIT = 500
_FILE_NAME_LIMIT = 120
_MAX_PASSWORD_CHARS = 200
# OWASP's p=5 equivalent of N=2^17: the same work in 16 MiB per hash instead of
# 128 MiB, so a burst of logins across the thread pool cannot exhaust memory.
_SCRYPT_N = 2**14
_SCRYPT_R = 8
_SCRYPT_P = 5
# Stored hashes may use only these, so a tampered row cannot ask for an
# enormous scrypt. Older ones are rewritten at the next successful login.
_SCRYPT_ACCEPTED = {(_SCRYPT_N, _SCRYPT_R, _SCRYPT_P), (2**14, 8, 1)}
_SESSIONS_PER_USER = 20
_TEXTS_PER_USER = 20
# Lab drafts stay off the ladder. Five is enough to try rewrites without
# pushing rated text out of the per-user text cap.
DRAFTS_PER_USER = 5
# Analytics rows are small, and a public beacon must not grow the database without a bound.
_EVENT_KEEP_DAYS = 90
_EVENT_KEEP_ROWS = 100_000
_EVENT_NAME = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*$")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")
_BLOB_NAME = re.compile(r"[A-Za-z0-9._-]{1,80}")
_ORIGINAL_NAME = re.compile(
    r"[0-9a-f]{32}(?:"
    + "|".join(re.escape(suffix) for suffix in sorted(SUPPORTED_SUFFIXES))
    + ")"
)
_DUMMY_PASSWORD_HASH: str | None = None


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pair_key(left_id: str, right_id: str) -> tuple[str, str]:
    return (left_id, right_id) if left_id < right_id else (right_id, left_id)


def strip_controls(value: str) -> str:
    """Drop NUL and other control characters so a field cannot break a log or header."""
    return _CONTROL.sub("", value).strip()


def _clean_label(label: str | None) -> str | None:
    """A user-supplied name, stripped and capped. Blank is not a name."""
    if label is None:
        return None
    cleaned = strip_controls(label)[:_LABEL_LIMIT]
    return cleaned or None


def _clean_note(note: str | None) -> str:
    if not note:
        return ""
    return strip_controls(note)[:_NOTE_LIMIT]


def clean_file_name(name: str | None) -> str:
    base = (name or "resume.txt").replace("\\", "/").split("/")[-1]
    base = strip_controls(base).strip().strip(".")
    if not base or base in {".", ".."}:
        return "resume.txt"
    return base[:_FILE_NAME_LIMIT]


def _password_bytes(password: str) -> bytes | None:
    if (
        not isinstance(password, str)
        or not password
        or len(password) > _MAX_PASSWORD_CHARS
    ):
        return None
    try:
        encoded = password.encode("utf-8")
    except UnicodeError:
        return None
    if len(encoded) > 1024:
        return None
    return encoded


def hash_password(password: str) -> str:
    encoded = _password_bytes(password)
    if encoded is None or len(password) < 8:
        raise ValueError("password length")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        encoded,
        salt=salt,
        n=_SCRYPT_N,
        r=_SCRYPT_R,
        p=_SCRYPT_P,
        dklen=32,
    )
    return f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}${salt.hex()}${digest.hex()}"


def _dummy_password_hash() -> str:
    global _DUMMY_PASSWORD_HASH
    if _DUMMY_PASSWORD_HASH is None:
        _DUMMY_PASSWORD_HASH = hash_password("dummy-password-value")
    return _DUMMY_PASSWORD_HASH


def _session_digest(raw: str) -> str | None:
    if not isinstance(raw, str) or not raw or len(raw) > 128:
        return None
    return hashlib.sha256(raw.encode()).hexdigest()


def verify_password(password: str, stored: str) -> bool:
    encoded = _password_bytes(password)
    if encoded is None:
        return False
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        n_i, r_i, p_i = int(n), int(r), int(p)
        if (n_i, r_i, p_i) not in _SCRYPT_ACCEPTED:
            return False
        if len(salt) != 32 or len(digest) != 64:
            return False
        check = hashlib.scrypt(
            encoded,
            salt=bytes.fromhex(salt),
            n=n_i,
            r=r_i,
            p=p_i,
            dklen=32,
        )
        return hmac.compare_digest(check, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


def needs_rehash(stored: str) -> bool:
    return not stored.startswith(f"scrypt${_SCRYPT_N}${_SCRYPT_R}${_SCRYPT_P}$")


def write_contained(root: Path, name: str, data: bytes) -> Path:
    """Write ``data`` as ``name`` inside ``root``. ``name`` is one path segment."""
    if not _BLOB_NAME.fullmatch(name):
        raise ValueError("name")
    root.mkdir(parents=True, exist_ok=True)
    base = root.resolve()
    blob = (base / name).resolve()
    if blob.parent != base:
        raise ValueError("path")
    _write_private(blob, data)
    return blob


def _write_private(blob: Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(blob, flags, 0o600)
    try:
        view = memoryview(data)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OSError("short write")
            view = view[written:]
        os.fchmod(fd, 0o600)
    except Exception:
        os.close(fd)
        blob.unlink(missing_ok=True)
        raise
    else:
        os.close(fd)


@dataclass
class User:
    id: str
    email: str
    name_on_resume: str
    level: str
    industry: str
    company: str | None
    school: str | None
    focus: str
    discipline: str
    scores_public: bool


@dataclass
class Resume:
    id: str
    user_id: str | None
    is_synthetic: bool
    anchor_slot: int | None
    anchor_level: str | None
    level: str | None
    discipline: str
    industry: str | None
    company: str | None
    file_name: str | None
    label: str | None
    note: str
    source_type: str | None
    content_sha256: str
    redacted_text: str | None
    published: bool
    purged: bool
    tombstoned: bool
    created_at: str


@dataclass
class Membership:
    resume_id: str
    pool_id: str
    elo: float
    match_count: int
    status: str
    error: str | None


def _user(row: sqlite3.Row) -> User:
    return User(
        id=row["id"],
        email=row["email"],
        name_on_resume=row["name_on_resume"],
        level=row["level"],
        industry=row["industry"],
        company=row["company"],
        school=row["school"],
        focus=row["focus"] or "",
        discipline=row["discipline"] or "",
        scores_public=bool(row["scores_public"]),
    )


def _resume(row: sqlite3.Row) -> Resume:
    return Resume(
        id=row["id"],
        user_id=row["user_id"],
        is_synthetic=bool(row["is_synthetic"]),
        anchor_slot=row["anchor_slot"],
        anchor_level=row["anchor_level"],
        level=row["level"],
        discipline=row["discipline"] or "",
        industry=row["industry"],
        company=row["company"],
        file_name=row["file_name"],
        label=row["label"],
        note=row["note"] or "",
        source_type=row["source_type"],
        content_sha256=row["content_sha256"],
        redacted_text=row["redacted_text"],
        published=bool(row["published"]),
        purged=bool(row["purged"]),
        tombstoned=bool(row["tombstoned"]),
        created_at=row["created_at"],
    )


def _membership(row: sqlite3.Row) -> Membership:
    return Membership(
        resume_id=row["resume_id"],
        pool_id=row["pool_id"],
        elo=row["elo"],
        match_count=row["match_count"],
        status=row["status"],
        error=row["error"],
    )


class Store:
    def __init__(self, path: Path, blob_dir: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        blob_dir.mkdir(parents=True, exist_ok=True)
        self.blob_dir = blob_dir
        self._lock = threading.RLock()
        # One refit per pool at a time. The fit itself runs outside ``_lock``.
        self._refit_locks: dict[str, threading.Lock] = {}
        self._comparisons_inflight: dict[tuple[str, str, str], Future[None]] = {}
        self._conn = sqlite3.connect(path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)
        self._ensure_focus_column()
        self._ensure_matches_keyed_by_id()
        self._conn.executescript(INDEXES)
        self._migrate()
        self._drop_original_files()

    def _migrate(self) -> None:
        """Additive migrations: the previous release can still read this file."""
        version = self._conn.execute("PRAGMA user_version").fetchone()[0]
        if version < 1:
            self._conn.executescript("""
                BEGIN;
                CREATE TABLE placement_plans (
                    resume_id TEXT NOT NULL,
                    pool_id TEXT NOT NULL,
                    opponents TEXT NOT NULL,
                    PRIMARY KEY (resume_id, pool_id)
                );
                PRAGMA user_version = 1;
                COMMIT;
            """)
        if version < 2:
            # Only the upgrade uses cache writes as a proxy for earlier spend.
            self._conn.executescript("""
                BEGIN;
                CREATE TABLE judge_attempts (at REAL NOT NULL);
                CREATE INDEX judge_attempts_at ON judge_attempts (at);
                INSERT INTO judge_attempts (at)
                    SELECT (julianday(created_at) - 2440587.5) * 86400
                    FROM comparisons WHERE julianday(created_at) > julianday('now', '-1 day');
                PRAGMA user_version = 2;
                COMMIT;
            """)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def check_readable(self) -> None:
        """Read an application table without requiring any accounts to exist."""
        with self._lock:
            self._conn.execute("SELECT 1 FROM users LIMIT 1").fetchone()

    def _ensure_focus_column(self) -> None:
        self._add_column("users", "focus", "TEXT NOT NULL DEFAULT ''")
        self._add_column("users", "discipline", "TEXT NOT NULL DEFAULT ''")
        self._add_column("users", "scores_public", "INTEGER NOT NULL DEFAULT 0")
        self._add_column("users", "school", "TEXT")
        self._add_column("resumes", "discipline", "TEXT")

    def _add_column(self, table: str, name: str, ddl: str) -> None:
        columns = {
            row["name"] for row in self._conn.execute(f"PRAGMA table_info({table})")
        }
        if name in columns:
            return
        self._conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
        self._conn.commit()

    def _ensure_matches_keyed_by_id(self) -> None:
        """Older databases made matches unique per content hash pair.

        Two résumés with the same redacted text (a version deleted and uploaded
        again, or two people on one template) then could never both record a
        match with the same opponent, so the second one was rated on nothing.
        """
        row = self._conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'matches'"
        ).fetchone()
        if row is None or "left_sha, right_sha)" not in row["sql"]:
            return
        self._conn.executescript(f"BEGIN;\n{_MATCHES_BY_ID}\nCOMMIT;")

    def _drop_original_files(self) -> None:
        """Older versions kept every uploaded file, contact details and all.

        Nothing reads them: the judge uses the redacted text in this database.
        Runs before the API serves, so ``incoming/`` only holds files left by a
        crash mid-upload.
        """
        rows = self._conn.execute(
            "SELECT file_path FROM resumes WHERE file_path IS NOT NULL"
        ).fetchall()
        for row in rows:
            self._unlink(row["file_path"])
        if rows:
            self._conn.execute(
                "UPDATE resumes SET file_path = NULL WHERE file_path IS NOT NULL"
            )
            self._conn.commit()
        incoming = self.blob_dir / "incoming"
        leftovers = [
            path
            for path in self.blob_dir.iterdir()
            if _ORIGINAL_NAME.fullmatch(path.name)
        ]
        if incoming.is_dir():
            leftovers.extend(incoming.iterdir())
        for path in leftovers:
            if path.is_file() and not path.is_symlink():
                path.unlink(missing_ok=True)

    def seed_anchors(self) -> None:
        with self._lock:
            for spec in all_anchors():
                resume_id = f"anchor-{spec.level}-{spec.slot}"
                text = redact(spec.text)
                digest = content_sha256(text)
                row = self._conn.execute(
                    "SELECT content_sha256 FROM resumes WHERE id = ?", (resume_id,)
                ).fetchone()
                if row is None:
                    self._conn.execute(
                        """
                        INSERT INTO resumes (
                            id, user_id, is_synthetic, anchor_slot, anchor_level, level,
                            content_sha256, redacted_text, published, created_at, note, label, file_name
                        ) VALUES (?, NULL, 1, ?, ?, ?, ?, ?, 0, ?, '', ?, ?)
                        """,
                        (
                            resume_id,
                            spec.slot,
                            spec.level,
                            spec.level,
                            digest,
                            text,
                            _now(),
                            f"Anchor {spec.slot + 1}",
                            "synthetic.txt",
                        ),
                    )
                elif row["content_sha256"] != digest:
                    played = self._conn.execute(
                        "SELECT COUNT(*) AS n FROM matches WHERE left_id = ? OR right_id = ?",
                        (resume_id, resume_id),
                    ).fetchone()["n"]
                    if played == 0:
                        self._conn.execute(
                            "UPDATE resumes SET content_sha256 = ?, redacted_text = ? WHERE id = ?",
                            (digest, text, resume_id),
                        )
                # Home row for this calibration résumé. User résumés never join
                # `intern` or `newgrad`. A field pool copies these rows later.
                self._insert_membership(resume_id, spec.level, "rated")
            self._conn.commit()

    def ensure_pool_anchors(self, pool_id: str) -> None:
        """Copy every calibration résumé into this pool. Level is not a pool."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT id FROM resumes WHERE is_synthetic = 1",
            ).fetchall()
            for row in rows:
                self._insert_membership(row["id"], pool_id, "rated")
            self._conn.commit()

    def create_user(
        self,
        *,
        email: str,
        password: str,
        name_on_resume: str,
        level: str,
        industry: str,
        company: str | None,
        focus: str = "",
        discipline: str = "",
        school: str | None = None,
    ) -> User:
        """Raises ``sqlite3.IntegrityError`` when the email is taken."""
        # scrypt takes tens of milliseconds. Holding the store lock for it would
        # stall every other request while someone signs up.
        password_hash = hash_password(password)
        with self._lock:
            user_id = uuid.uuid4().hex
            self._conn.execute(
                """
                INSERT INTO users (
                    id, email, password_hash, name_on_resume, level, industry, company, school, focus,
                    discipline, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    email.lower(),
                    password_hash,
                    name_on_resume,
                    level,
                    industry,
                    company,
                    school,
                    focus,
                    discipline,
                    _now(),
                ),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            return _user(row)

    def authenticate(self, email: str, password: str) -> User | None:
        if _password_bytes(password) is None:
            verify_password("dummy-password-value", _dummy_password_hash())
            return None
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM users WHERE email = ? AND deleted_at IS NULL",
                (email.strip().lower(),),
            ).fetchone()
        stored = row["password_hash"] if row else _dummy_password_hash()
        if row is None or not verify_password(password, stored):
            return None
        if needs_rehash(stored):
            upgraded = hash_password(password)
            with self._lock:
                # Only if nothing replaced the hash while this one was computed.
                self._conn.execute(
                    "UPDATE users SET password_hash = ? WHERE id = ? AND password_hash = ?",
                    (upgraded, row["id"], stored),
                )
                self._conn.commit()
        return _user(row)

    def get_user(self, user_id: str) -> User | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM users WHERE id = ? AND deleted_at IS NULL",
                (user_id,),
            ).fetchone()
            return _user(row) if row else None

    def update_user(
        self,
        user_id: str,
        *,
        name_on_resume: str,
        company: str | None,
        discipline: str,
        school: str | None = None,
    ) -> User:
        with self._lock:
            self._conn.execute(
                """
                UPDATE users
                SET name_on_resume = ?, company = ?, school = ?, discipline = ?
                WHERE id = ? AND deleted_at IS NULL
                """,
                (name_on_resume, company, school, discipline, user_id),
            )
            self._conn.commit()
            return self.get_user(user_id)  # type: ignore[return-value]

    def set_scores_public(self, user_id: str, public: bool) -> User:
        with self._lock:
            self._conn.execute(
                "UPDATE users SET scores_public = ? WHERE id = ? AND deleted_at IS NULL",
                (1 if public else 0, user_id),
            )
            self._conn.commit()
            return self.get_user(user_id)  # type: ignore[return-value]

    def latest_published(self, user_id: str) -> Resume | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT * FROM resumes
                WHERE user_id = ? AND published = 1 AND tombstoned = 0
                ORDER BY created_at DESC LIMIT 1
                """,
                (user_id,),
            ).fetchone()
            return _resume(row) if row else None

    def search_people(
        self, viewer_id: str, query: str, *, limit: int = 20
    ) -> list[User]:
        """Name search. A blank query matches no one. Email is never selected into the response."""
        cleaned = strip_controls(query)
        if not cleaned:
            return []
        escaped = cleaned.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM users
                WHERE deleted_at IS NULL AND id != ? AND name_on_resume LIKE ? ESCAPE '\\'
                ORDER BY name_on_resume
                LIMIT ?
                """,
                (viewer_id, f"%{escaped}%", limit),
            ).fetchall()
            return [_user(row) for row in rows]

    def connection_row(self, left_id: str, right_id: str) -> sqlite3.Row | None:
        low, high = _pair_key(left_id, right_id)
        with self._lock:
            return self._conn.execute(
                "SELECT * FROM connections WHERE user_low = ? AND user_high = ?",
                (low, high),
            ).fetchone()

    def connection_state(self, viewer_id: str, other_id: str) -> str:
        """``none``, ``outgoing``, ``incoming``, or ``connected`` from the viewer's side."""
        if viewer_id == other_id:
            return "self"
        row = self.connection_row(viewer_id, other_id)
        if row is None:
            return "none"
        if row["status"] == "accepted":
            return "connected"
        if row["requester_id"] == viewer_id:
            return "outgoing"
        return "incoming"

    def request_connection(self, requester_id: str, addressee_id: str) -> str:
        """Pending, or accepted when the other person already asked. Raises ValueError for self."""
        if requester_id == addressee_id:
            raise ValueError("self")
        if self.get_user(addressee_id) is None:
            raise KeyError(addressee_id)
        low, high = _pair_key(requester_id, addressee_id)
        with self._lock:
            # Two processes can both see no row. The pair is the primary key,
            # so the loser retries and treats the existing request as mutual.
            for _attempt in range(2):
                row = self._conn.execute(
                    "SELECT * FROM connections WHERE user_low = ? AND user_high = ?",
                    (low, high),
                ).fetchone()
                now = _now()
                if row is None:
                    try:
                        self._conn.execute(
                            """
                            INSERT INTO connections (
                                user_low, user_high, requester_id, status, created_at, updated_at
                            ) VALUES (?, ?, ?, 'pending', ?, ?)
                            """,
                            (low, high, requester_id, now, now),
                        )
                        self._conn.commit()
                        return "pending"
                    except sqlite3.IntegrityError:
                        self._conn.rollback()
                        continue
                if row["status"] == "accepted":
                    return "accepted"
                if row["requester_id"] != requester_id:
                    self._conn.execute(
                        """
                        UPDATE connections SET status = 'accepted', updated_at = ?
                        WHERE user_low = ? AND user_high = ?
                        """,
                        (now, low, high),
                    )
                    self._conn.commit()
                    return "accepted"
                return "pending"
            raise sqlite3.IntegrityError("connection pair")

    def accept_connection(self, actor_id: str, other_id: str) -> bool:
        """Accept a pending request that the other person sent."""
        low, high = _pair_key(actor_id, other_id)
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM connections WHERE user_low = ? AND user_high = ?",
                (low, high),
            ).fetchone()
            if (
                row is None
                or row["status"] != "pending"
                or row["requester_id"] == actor_id
            ):
                return False
            self._conn.execute(
                """
                UPDATE connections SET status = 'accepted', updated_at = ?
                WHERE user_low = ? AND user_high = ?
                """,
                (_now(), low, high),
            )
            self._conn.commit()
            return True

    def decline_connection(self, actor_id: str, other_id: str) -> bool:
        """Drop a pending request the other person sent, so either person can ask again."""
        low, high = _pair_key(actor_id, other_id)
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM connections WHERE user_low = ? AND user_high = ?",
                (low, high),
            ).fetchone()
            if (
                row is None
                or row["status"] != "pending"
                or row["requester_id"] != other_id
            ):
                return False
            self._conn.execute(
                "DELETE FROM connections WHERE user_low = ? AND user_high = ?",
                (low, high),
            )
            self._conn.commit()
            return True

    def remove_connection(self, actor_id: str, other_id: str) -> bool:
        """Withdraw a request you sent, or disconnect an accepted pair."""
        low, high = _pair_key(actor_id, other_id)
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM connections WHERE user_low = ? AND user_high = ?",
                (low, high),
            ).fetchone()
            if row is None:
                return False
            if row["status"] == "pending" and row["requester_id"] != actor_id:
                return False
            self._conn.execute(
                "DELETE FROM connections WHERE user_low = ? AND user_high = ?",
                (low, high),
            )
            self._conn.commit()
            return True

    def list_connection_users(self, user_id: str) -> dict[str, list[User]]:
        """Incoming requests, outgoing requests, and accepted connections."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM connections WHERE user_low = ? OR user_high = ?",
                (user_id, user_id),
            ).fetchall()
            grouped: dict[str, list[User]] = {
                "incoming": [],
                "outgoing": [],
                "connected": [],
            }
            for row in rows:
                other_id = (
                    row["user_high"] if row["user_low"] == user_id else row["user_low"]
                )
                other = self._conn.execute(
                    "SELECT * FROM users WHERE id = ? AND deleted_at IS NULL",
                    (other_id,),
                ).fetchone()
                if other is None:
                    continue
                person = _user(other)
                if row["status"] == "accepted":
                    grouped["connected"].append(person)
                elif row["requester_id"] == user_id:
                    grouped["outgoing"].append(person)
                else:
                    grouped["incoming"].append(person)
            return grouped

    def create_session(self, user_id: str, *, days: int = 30) -> str:
        """A new sign-in token. Expired sessions go, and each user keeps the newest few."""
        raw = secrets.token_urlsafe(32)
        expires = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
        with self._lock:
            self._conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (_now(),))
            self._conn.execute(
                "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
                (hashlib.sha256(raw.encode()).hexdigest(), user_id, expires),
            )
            self._conn.execute(
                """
                DELETE FROM sessions
                WHERE user_id = ? AND token_hash NOT IN (
                    SELECT token_hash FROM sessions WHERE user_id = ?
                    ORDER BY expires_at DESC LIMIT ?
                )
                """,
                (user_id, user_id, _SESSIONS_PER_USER),
            )
            self._conn.commit()
        return raw

    def user_for_token(self, raw: str) -> User | None:
        digest = _session_digest(raw)
        if digest is None:
            return None
        with self._lock:
            row = self._conn.execute(
                """
                SELECT users.* FROM sessions
                JOIN users ON users.id = sessions.user_id
                WHERE sessions.token_hash = ? AND sessions.expires_at > ? AND users.deleted_at IS NULL
                """,
                (digest, _now()),
            ).fetchone()
            return _user(row) if row else None

    def delete_session(self, raw: str) -> None:
        digest = _session_digest(raw)
        if digest is None:
            return
        with self._lock:
            self._conn.execute("DELETE FROM sessions WHERE token_hash = ?", (digest,))
            self._conn.commit()

    def delete_account(self, user_id: str) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE resumes
                SET redacted_text = NULL, purged = 1, tombstoned = 1,
                    company = NULL, file_name = NULL, note = '', label = NULL
                WHERE user_id = ?
                """,
                (user_id,),
            )
            self._conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            self._conn.execute(
                "DELETE FROM connections WHERE user_low = ? OR user_high = ? OR requester_id = ?",
                (user_id, user_id, user_id),
            )
            self._conn.execute(
                """
                UPDATE users
                SET email = ?, name_on_resume = '', company = NULL, school = NULL, deleted_at = ?, password_hash = ?
                WHERE id = ?
                """,
                (f"deleted-{user_id}@invalid", _now(), "scrypt$deleted", user_id),
            )
            self._conn.execute("DELETE FROM events WHERE user_id = ?", (user_id,))
            self._conn.commit()

    def add_resume(
        self,
        *,
        user: User,
        file_name: str,
        source_type: str,
        redacted_text: str,
        note: str,
        published: bool,
        label: str | None = None,
    ) -> tuple[Resume, bool]:
        """Returns the résumé and whether this call stored its text.

        Only the redacted text is kept, never the uploaded file. ``label`` is the
        name the user typed. When it is missing, a published résumé is named
        ``vN`` and a draft is left unnamed (shown as Draft). Uploading a version
        again whose text was purged by the per-user cap restores that text
        instead of returning a version that cannot be scored.
        """
        digest = content_sha256(redacted_text)
        provided = _clean_label(label)
        note = _clean_note(note)
        file_name = clean_file_name(file_name)
        with self._lock, self._conn:
            existing = self._conn.execute(
                """
                SELECT * FROM resumes
                WHERE user_id = ? AND content_sha256 = ? AND tombstoned = 0
                """,
                (user.id, digest),
            ).fetchone()
            if existing is not None:
                resume = _resume(existing)
                restored = resume.redacted_text is None
                if restored:
                    self._conn.execute(
                        """
                        UPDATE resumes
                        SET redacted_text = ?, purged = 0, file_name = ?, source_type = ?
                        WHERE id = ?
                        """,
                        (redacted_text, file_name, source_type, resume.id),
                    )
                    self._purge_overflow(user.id, protect=resume.id)
                if published and not resume.published:
                    stored_label = provided or self._label_or_next(
                        user.id, resume.label
                    )
                    self._conn.execute(
                        "UPDATE resumes SET published = 1, label = ?, note = ? WHERE id = ?",
                        (stored_label, note or resume.note, resume.id),
                    )
                    self._publication_jobs(resume.id, resume.discipline)
                elif not restored:
                    return resume, False
                return self._resume_by_id(resume.id), restored

            resume_id = uuid.uuid4().hex
            stored_label = provided or (
                self._next_label(user.id) if published else None
            )
            self._conn.execute(
                """
                INSERT INTO resumes (
                    id, user_id, is_synthetic, level, discipline, industry, company, file_name, label, note,
                    source_type, content_sha256, redacted_text, published, created_at
                ) VALUES (?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    resume_id,
                    user.id,
                    user.level,
                    user.discipline,
                    user.industry,
                    user.company,
                    file_name,
                    stored_label,
                    note,
                    source_type,
                    digest,
                    redacted_text,
                    1 if published else 0,
                    _now(),
                ),
            )
            self._purge_overflow(user.id)
            if published:
                self._publication_jobs(resume_id, user.discipline)
            return self._resume_by_id(resume_id), True

    def _publication_jobs(self, resume_id: str, discipline: str) -> None:
        """The restart scan must see both jobs as soon as it can see the publication."""
        self._insert_membership(resume_id, OVERALL_POOL, "placing")
        if discipline in FIELD_IDS:
            self._insert_membership(resume_id, field_pool(discipline), "placing")

    def publish(self, user_id: str, resume_id: str) -> Resume | None:
        with self._lock, self._conn:
            row = self._conn.execute(
                """
                SELECT * FROM resumes
                WHERE id = ? AND user_id = ? AND tombstoned = 0 AND is_synthetic = 0
                """,
                (resume_id, user_id),
            ).fetchone()
            if row is None:
                return None
            resume = _resume(row)
            if resume.published:
                return resume
            label = self._label_or_next(user_id, resume.label)
            self._conn.execute(
                "UPDATE resumes SET published = 1, label = ? WHERE id = ?",
                (label, resume_id),
            )
            self._publication_jobs(resume_id, resume.discipline)
            return self._resume_by_id(resume_id)

    def rename_resume(self, user_id: str, resume_id: str, label: str) -> Resume | None:
        """Replace the name of one live résumé owned by ``user_id``.

        A blank name is refused. Synthetic anchors and other people's résumés
        are left alone. The text, the note, and every match stay as they are.
        """
        with self._lock:
            row = self._conn.execute(
                """
                SELECT * FROM resumes
                WHERE id = ? AND user_id = ? AND tombstoned = 0 AND is_synthetic = 0
                """,
                (resume_id, user_id),
            ).fetchone()
            if row is None:
                return None
            cleaned = _clean_label(label)
            if cleaned is None:
                raise ValueError("empty label")
            self._conn.execute(
                "UPDATE resumes SET label = ? WHERE id = ? AND user_id = ?",
                (cleaned, resume_id, user_id),
            )
            self._conn.commit()
            return self._resume_by_id(resume_id)

    def delete_resume(self, user_id: str, resume_id: str) -> bool:
        """Tombstone one résumé owned by ``user_id``.

        The extracted text goes away. Match rows stay so other ratings still
        stand. Synthetic anchors and other people's résumés are refused.
        """
        with self._lock:
            row = self._conn.execute(
                "SELECT user_id, is_synthetic, tombstoned FROM resumes WHERE id = ?",
                (resume_id,),
            ).fetchone()
            if (
                row is None
                or row["is_synthetic"]
                or row["user_id"] != user_id
                or row["tombstoned"]
            ):
                return False
            self._conn.execute(
                """
                UPDATE resumes
                SET redacted_text = NULL, purged = 1, tombstoned = 1,
                    company = NULL, file_name = NULL, note = '', label = NULL
                WHERE id = ? AND user_id = ? AND is_synthetic = 0
                """,
                (resume_id, user_id),
            )
            self._conn.commit()
            return True

    def list_published(self, user_id: str) -> list[Resume]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM resumes
                WHERE user_id = ? AND published = 1 AND tombstoned = 0
                ORDER BY created_at
                """,
                (user_id,),
            ).fetchall()
            return [_resume(row) for row in rows]

    def list_drafts(self, user_id: str) -> list[Resume]:
        """Unpublished résumés that still have text, oldest first."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT * FROM resumes
                WHERE user_id = ? AND published = 0 AND tombstoned = 0
                  AND redacted_text IS NOT NULL
                ORDER BY created_at
                """,
                (user_id,),
            ).fetchall()
            return [_resume(row) for row in rows]

    def find_owned_text(self, user_id: str, digest: str) -> Resume | None:
        """The live résumé with this text hash, published or draft."""
        with self._lock:
            row = self._conn.execute(
                """
                SELECT * FROM resumes
                WHERE user_id = ? AND content_sha256 = ? AND tombstoned = 0
                """,
                (user_id, digest),
            ).fetchone()
            return None if row is None else _resume(row)

    def published_owner_ids(self) -> list[str]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT DISTINCT user_id FROM resumes
                WHERE published = 1 AND tombstoned = 0 AND user_id IS NOT NULL
                ORDER BY user_id
                """
            ).fetchall()
            return [row["user_id"] for row in rows]

    def get_resume(self, resume_id: str) -> Resume | None:
        with self._lock:
            return self._resume_by_id(resume_id)

    def previous_published(self, user_id: str, before_created_at: str) -> Resume | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT * FROM resumes
                WHERE user_id = ? AND published = 1 AND tombstoned = 0 AND created_at < ?
                ORDER BY created_at DESC LIMIT 1
                """,
                (user_id, before_created_at),
            ).fetchone()
            return _resume(row) if row else None

    def _insert_membership(self, resume_id: str, pool_id: str, status: str) -> None:
        self._conn.execute(
            """
            INSERT INTO memberships (resume_id, pool_id, elo, match_count, status)
            VALUES (?, ?, 1000, 0, ?)
            ON CONFLICT (resume_id, pool_id) DO NOTHING
            """,
            (resume_id, pool_id, status),
        )

    def ensure_membership(
        self, resume_id: str, pool_id: str, *, status: str = "placing"
    ) -> Membership:
        with self._lock:
            self._insert_membership(resume_id, pool_id, status)
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM memberships WHERE resume_id = ? AND pool_id = ?",
                (resume_id, pool_id),
            ).fetchone()
            return _membership(row)

    def memberships_for(self, resume_id: str) -> dict[str, Membership]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM memberships WHERE resume_id = ?",
                (resume_id,),
            ).fetchall()
            return {row["pool_id"]: _membership(row) for row in rows}

    def set_status(
        self, resume_id: str, pool_id: str, status: str, error: str | None = None
    ) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE memberships SET status = ?, error = ? WHERE resume_id = ? AND pool_id = ?",
                (status, error, resume_id, pool_id),
            )
            if status == "rated":
                self._conn.execute(
                    "DELETE FROM placement_plans WHERE resume_id = ? AND pool_id = ?",
                    (resume_id, pool_id),
                )

    def placement_plan(self, resume_id: str, pool_id: str) -> list[str] | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT opponents FROM placement_plans WHERE resume_id = ? AND pool_id = ?",
                (resume_id, pool_id),
            ).fetchone()
            return json.loads(row["opponents"]) if row else None

    def save_plan(self, resume_id: str, pool_id: str, opponents: list[str]) -> None:
        with self._lock, self._conn:
            self._conn.execute(
                """INSERT INTO placement_plans (resume_id, pool_id, opponents) VALUES (?, ?, ?)
                   ON CONFLICT (resume_id, pool_id) DO UPDATE SET opponents = excluded.opponents""",
                (resume_id, pool_id, json.dumps(opponents)),
            )

    def candidates(self, pool_id: str, *, exclude_sha: str = "") -> list[Candidate]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT resumes.id, resumes.anchor_slot, memberships.elo
                FROM memberships
                JOIN resumes ON resumes.id = memberships.resume_id
                WHERE memberships.pool_id = ?
                  AND resumes.tombstoned = 0
                  AND resumes.redacted_text IS NOT NULL
                  AND resumes.content_sha256 != ?
                ORDER BY memberships.rowid
                """,
                (pool_id, exclude_sha),
            ).fetchall()
            return [
                Candidate(id=row["id"], elo=row["elo"], anchor_slot=row["anchor_slot"])
                for row in rows
            ]

    def played_with(self, pool_id: str, resume_id: str) -> set[str]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT left_id, right_id FROM matches
                WHERE pool_id = ? AND (left_id = ? OR right_id = ?)
                """,
                (pool_id, resume_id, resume_id),
            ).fetchall()
            return {
                row["right_id"] if row["left_id"] == resume_id else row["left_id"]
                for row in rows
            }

    def match_outcomes(self, pool_id: str, resume_id: str) -> list[tuple[str, float]]:
        """``(opponent_id, P(resume beats opponent))`` for matches in this pool.

        Stored rows keep the lower content hash on the left, so ``p_left`` is
        not always this résumé's win probability.
        """
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT left_id, right_id, p_left FROM matches
                WHERE pool_id = ? AND (left_id = ? OR right_id = ?)
                ORDER BY created_at, rowid
                """,
                (pool_id, resume_id, resume_id),
            ).fetchall()
        outcomes: list[tuple[str, float]] = []
        for row in rows:
            if row["left_id"] == resume_id:
                outcomes.append((row["right_id"], row["p_left"]))
            else:
                outcomes.append((row["left_id"], 1.0 - row["p_left"]))
        return outcomes

    def save_match(
        self,
        *,
        pool_id: str,
        left_id: str,
        left_sha: str,
        right_id: str,
        right_sha: str,
        p_left: float,
        model: str,
    ) -> None:
        if left_sha == right_sha:
            return
        if left_sha > right_sha:
            left_id, right_id = right_id, left_id
            left_sha, right_sha = right_sha, left_sha
            p_left = 1 - p_left
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO matches (id, pool_id, left_id, right_id, left_sha, right_sha, p_left, model, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (pool_id, left_id, right_id) DO NOTHING
                """,
                (
                    uuid.uuid4().hex,
                    pool_id,
                    left_id,
                    right_id,
                    left_sha,
                    right_sha,
                    p_left,
                    model,
                    _now(),
                ),
            )
            self._conn.commit()

    def refit(self, pool_id: str) -> None:
        """Refit every rating in ``pool_id`` from all of its matches.

        Only reading the pool and writing the ratings hold the store lock. The
        fit runs under a per-pool lock, so a large pool no longer stalls every
        request, and two refits of one pool cannot write stale ratings over a
        newer fit.
        """
        # Include time waiting on the per-pool lock as well as the fit and commit.
        with measure_refit():
            self._refit(pool_id)

    def _refit(self, pool_id: str) -> None:
        with self._lock:
            pool_lock = self._refit_locks.setdefault(pool_id, threading.Lock())
        with pool_lock:
            with self._lock:
                members = self._conn.execute(
                    "SELECT resume_id, elo FROM memberships WHERE pool_id = ? ORDER BY resume_id",
                    (pool_id,),
                ).fetchall()
                rows = self._conn.execute(
                    "SELECT left_id, right_id, p_left FROM matches WHERE pool_id = ?",
                    (pool_id,),
                ).fetchall()
            if not members:
                return
            ids = [row["resume_id"] for row in members]
            index = {resume_id: position for position, resume_id in enumerate(ids)}
            observations = []
            counts = dict.fromkeys(ids, 0)
            for row in rows:
                if row["left_id"] not in index or row["right_id"] not in index:
                    continue
                observations.append(
                    (index[row["left_id"]], index[row["right_id"]], row["p_left"])
                )
                counts[row["left_id"]] += 1
                counts[row["right_id"]] += 1
            ratings = fit_elo(
                len(ids), observations, start=[row["elo"] for row in members]
            )
            with self._lock:
                self._conn.executemany(
                    "UPDATE memberships SET elo = ?, match_count = ? WHERE resume_id = ? AND pool_id = ?",
                    [
                        (elo, counts[resume_id], resume_id, pool_id)
                        for resume_id, elo in zip(ids, ratings)
                    ],
                )
                self._conn.commit()

    def category_scores(self, resume_id: str) -> dict[str, float]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT category_id, elo FROM category_scores WHERE resume_id = ?",
                (resume_id,),
            ).fetchall()
            return {row["category_id"]: row["elo"] for row in rows}

    def set_categories(self, resume_id: str, scores: dict[str, float]) -> None:
        """Replace this résumé's quality scores in one commit, so a reader never sees a partial set."""
        if not scores:
            return
        with self._lock:
            self._conn.executemany(
                """
                INSERT INTO category_scores (resume_id, category_id, elo)
                VALUES (?, ?, ?)
                ON CONFLICT (resume_id, category_id) DO UPDATE SET elo = excluded.elo
                """,
                [(resume_id, category_id, elo) for category_id, elo in scores.items()],
            )
            self._conn.commit()

    def has_categories(self, resume_id: str) -> bool:
        return bool(self.category_scores(resume_id))

    @contextmanager
    def comparison_flight(
        self, scope: str, left_sha: str, right_sha: str
    ) -> Iterator[None]:
        """Waiters read the saved result or share the failure, not a second paid attempt."""
        a, b = sorted((left_sha, right_sha))
        key = (scope, a, b)
        with self._lock:
            flight = self._comparisons_inflight.get(key)
            leader = flight is None
            if leader:
                flight = self._comparisons_inflight[key] = Future()
        if not leader:
            flight.result()
            yield
            return
        try:
            yield
        except BaseException as error:
            flight.set_exception(error)
            raise
        else:
            flight.set_result(None)
        finally:
            with self._lock:
                del self._comparisons_inflight[key]

    def comparison_payload(
        self, pool_key: str, left_sha: str, right_sha: str
    ) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT payload FROM comparisons WHERE pool_key = ? AND left_sha = ? AND right_sha = ?",
                (pool_key, left_sha, right_sha),
            ).fetchone()
            return row["payload"] if row else None

    def comparisons_touching(
        self, pool_key: str, sha: str
    ) -> list[tuple[str, str, str]]:
        """``(left_sha, right_sha, payload)`` for cached comparisons involving ``sha``."""
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT left_sha, right_sha, payload FROM comparisons
                WHERE pool_key = ? AND (left_sha = ? OR right_sha = ?)
                """,
                (pool_key, sha, sha),
            ).fetchall()
            return [(row["left_sha"], row["right_sha"], row["payload"]) for row in rows]

    def save_comparison(
        self, pool_key: str, left_sha: str, right_sha: str, payload: str
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO comparisons (pool_key, left_sha, right_sha, payload, created_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (pool_key, left_sha, right_sha) DO NOTHING
                """,
                (pool_key, left_sha, right_sha, payload, _now()),
            )
            self._conn.commit()

    def analytics_summary(self, days: int) -> dict:
        with self._lock:
            return summarize(self._conn, days=days)

    def record_event(self, name: str, *, user_id: str | None, props: dict) -> None:
        """Append one analytics row. ``props`` is a small JSON object of labels and counts."""
        if not _EVENT_NAME.fullmatch(name):
            raise ValueError("bad event name")
        if user_id is not None and (len(user_id) > 64 or not user_id.isalnum()):
            raise ValueError("bad event user")
        payload = json.dumps(props, sort_keys=True, separators=(",", ":"))
        if len(payload) > 500:
            raise ValueError("bad event props")
        with self._lock:
            self._conn.execute(
                "INSERT INTO events (at, name, user_id, props) VALUES (?, ?, ?, ?)",
                (_now(), name, user_id, payload),
            )
            self._prune_events()
            self._conn.commit()

    def _prune_events(self) -> None:
        cutoff = (
            datetime.now(timezone.utc) - timedelta(days=_EVENT_KEEP_DAYS)
        ).isoformat()
        self._conn.execute("DELETE FROM events WHERE at < ?", (cutoff,))
        extra = (
            self._conn.execute("SELECT COUNT(*) AS n FROM events").fetchone()["n"]
            - _EVENT_KEEP_ROWS
        )
        if extra > 0:
            self._conn.execute(
                "DELETE FROM events WHERE id IN (SELECT id FROM events ORDER BY id ASC LIMIT ?)",
                (extra,),
            )

    def judge_attempts(self, since: float) -> list[float]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT at FROM judge_attempts WHERE at > ?", (since,)
            ).fetchall()
        return [row["at"] for row in rows]

    def reserve_judgment(self, now: float, cutoff: float) -> None:
        """Commit before contacting the judge: a timeout can still incur a charge."""
        with self._lock, self._conn:
            self._conn.execute("DELETE FROM judge_attempts WHERE at <= ?", (cutoff,))
            self._conn.execute("INSERT INTO judge_attempts (at) VALUES (?)", (now,))

    def pool_rows(self, pool_id: str) -> list[sqlite3.Row]:
        with self._lock:
            return self._conn.execute(
                """
                SELECT resumes.id, resumes.level, resumes.industry, resumes.company,
                       resumes.is_synthetic, resumes.tombstoned, memberships.elo, memberships.status
                FROM memberships
                JOIN resumes ON resumes.id = memberships.resume_id
                WHERE memberships.pool_id = ?
                """,
                (pool_id,),
            ).fetchall()

    def incomplete_jobs(self) -> list[tuple[str, str]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT memberships.resume_id, memberships.pool_id
                FROM memberships
                JOIN resumes ON resumes.id = memberships.resume_id
                WHERE memberships.status IN ('placing', 'provisional')
                  AND resumes.is_synthetic = 0
                  AND resumes.tombstoned = 0
                """
            ).fetchall()
            return [(row["resume_id"], row["pool_id"]) for row in rows]

    def _resume_by_id(self, resume_id: str) -> Resume | None:
        row = self._conn.execute(
            "SELECT * FROM resumes WHERE id = ?", (resume_id,)
        ).fetchone()
        return _resume(row) if row else None

    def _next_label(self, user_id: str) -> str:
        """Smallest ``vN`` that is not already the name of one of this user's live résumés."""
        rows = self._conn.execute(
            """
            SELECT label FROM resumes
            WHERE user_id = ? AND tombstoned = 0 AND label IS NOT NULL AND label != ''
            """,
            (user_id,),
        ).fetchall()
        taken = {row["label"] for row in rows}
        number = 1
        while f"v{number}" in taken:
            number += 1
        return f"v{number}"

    def _label_or_next(self, user_id: str, current: str | None) -> str:
        """Keep a stored name. Only a blank label falls back to ``vN``."""
        kept = _clean_label(current)
        if kept:
            return kept
        return self._next_label(user_id)

    def _purge_overflow(self, user_id: str, *, protect: str | None = None) -> None:
        """Keep the newest stored texts per user. ``protect`` counts as one and is never purged."""
        keep = _TEXTS_PER_USER
        rows = self._conn.execute(
            """
            SELECT id FROM resumes
            WHERE user_id = ? AND purged = 0 AND redacted_text IS NOT NULL
            ORDER BY created_at DESC
            """,
            (user_id,),
        ).fetchall()
        if protect is not None:
            rows = [row for row in rows if row["id"] != protect]
            keep -= 1
        for row in rows[keep:]:
            self._conn.execute(
                "UPDATE resumes SET redacted_text = NULL, purged = 1 WHERE id = ?",
                (row["id"],),
            )

    def _unlink(self, path: str | None) -> None:
        if not path:
            return
        root = self.blob_dir.resolve()
        candidate = Path(path)
        if not candidate.is_absolute():
            candidate = root / candidate
        try:
            parent = candidate.parent.resolve()
            parent.relative_to(root)
        except (OSError, ValueError):
            return
        if parent != root and root not in parent.parents:
            return
        try:
            candidate.unlink(missing_ok=True)
        except OSError:
            return
