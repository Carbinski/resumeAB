"""First-party analytics: what is counted, and what must never be stored or logged."""

import json
import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from resume_ab.analytics import (
    RequestStats,
    analytics_token_from_env,
    configure_process_logging,
    main,
    summarize,
)
from resume_ab.api import SLOW_VERSIONS_MS, create_app
from resume_ab.limits import EVENTS_PER_ADDRESS, Rule
from resume_ab.store import Store, _EVENT_KEEP_ROWS
from tests.fakes import ScriptedJudge
from tests.test_api import RESUME, SECOND, _signup

TOKEN = "analytics-token-value"


def _open(tmp_path: Path, token: str | None = None) -> tuple[TestClient, Store]:
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    app = create_app(store, ScriptedJudge(), sync=True, analytics_token=token)
    return TestClient(app), store


def _rows(store: Store) -> list[tuple[str, str | None, str]]:
    return [
        (row["name"], row["user_id"], row["props"])
        for row in store._conn.execute(
            "SELECT name, user_id, props FROM events ORDER BY id"
        )
    ]


def _upload(client: TestClient, name: str, text: str, *, draft: str = "true") -> dict:
    response = client.post(
        "/versions",
        files={"file": (name, text.encode(), "text/plain")},
        data={"note": "", "draft": draft},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_signup_upload_and_compare_are_counted_without_personal_text(
    tmp_path: Path, caplog
):
    client, store = _open(tmp_path)
    with caplog.at_level(logging.INFO, logger="resume_ab.access"):
        _signup(client, "ada@example.test", "Northwind")
        failed = client.post(
            "/auth/login",
            json={"email": "ada@example.test", "password": "wrong-password"},
        )
        assert failed.status_code == 401
        client.get("/people", params={"q": "Ada Lovelace"})
        _upload(client, "resume.txt", RESUME, draft="false")
        first = _upload(client, "one.txt", RESUME, draft="true")
        second = _upload(client, "two.txt", SECOND, draft="true")
        compared = client.post(
            "/compare",
            json={"aId": first["id"], "bId": second["id"], "role": "overall"},
        )
        assert compared.status_code == 200, compared.text
        again = client.post(
            "/compare",
            json={"aId": first["id"], "bId": second["id"], "role": "overall"},
        )
        assert again.status_code == 200, again.text

    blob = "\n".join(props for _name, _user, props in _rows(store))
    assert "ada@example.test" not in blob
    assert "wrong-password" not in blob
    assert "Lovelace" not in blob
    assert "Birch" not in blob
    assert "resume.txt" not in blob
    assert "ada@example.test" not in caplog.text
    assert "wrong-password" not in caplog.text
    assert "Lovelace" not in caplog.text
    assert "POST /auth/login 401" in caplog.text
    assert "GET /people 200" in caplog.text

    names = [name for name, _user, _props in _rows(store)]
    assert names.count("auth.signup") == 1
    assert names.count("auth.login_failed") == 1
    assert "resume.upload" in names
    assert names.count("placement.finished") == 2
    assert names.count("compare") == 2
    signup = next(props for name, _user, props in _rows(store) if name == "auth.signup")
    assert json.loads(signup) == {"discipline": "software"}
    compares = [
        json.loads(props) for name, _user, props in _rows(store) if name == "compare"
    ]
    assert compares[0] == {"cached": False, "scope": "overall"}
    assert compares[1] == {"cached": True, "scope": "overall"}
    placements = [
        json.loads(props)
        for name, _user, props in _rows(store)
        if name == "placement.finished"
    ]
    assert {item["pool"] for item in placements} == {"overall", "software"}
    assert {item["status"] for item in placements} == {"rated"}
    for item in placements:
        assert item["refit_count"] == item["matches"] + 1
        assert 0 <= item["refit_ms"] <= item["execution_ms"]
        assert abs(item["age_ms"] - item["queue_ms"] - item["execution_ms"]) <= 1


def test_placement_medians_ignore_missing_timings_on_older_events(tmp_path: Path):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    for props in (
        {"age_ms": 100},
        {"age_ms": 125, "queue_ms": 25, "execution_ms": 100, "refit_ms": 5},
        {"age_ms": 30, "queue_ms": 0, "execution_ms": 30, "refit_ms": 3},
    ):
        store.record_event("placement.finished", user_id=None, props=props)
    placements = store.analytics_summary(7)["placements"]
    assert placements["medianAgeMs"] == 100
    assert placements["medianQueueMs"] == 12
    assert placements["medianExecutionMs"] == 65
    assert placements["medianRefitMs"] == 4


def test_p95_uses_only_recent_get_versions_requests():
    stats = RequestStats()
    for elapsed in range(1, 21):
        stats.record("GET", "/versions", 200, elapsed)
    stats.record("POST", "/versions", 200, 10_000)
    reads, uploads = stats.snapshot()
    assert reads["p95Ms"] == 19
    assert reads["p95Samples"] == 20
    assert "p95Ms" not in uploads

    for _ in range(100):
        stats.record("GET", "/versions", 200, 10_000)
    for _ in range(1024):
        stats.record("GET", "/versions", 200, 1.25)
    reads, _ = stats.snapshot()
    assert reads["p95Samples"] == 1024
    assert reads["p95Ms"] == 1.25
    assert reads["maxMs"] == 10_000


def test_client_events_are_whitelisted_and_account_deletion_drops_theirs(
    tmp_path: Path,
):
    client, store = _open(tmp_path)
    anon = TestClient(client.app)
    assert anon.post("/events", json={"name": "page.view"}).status_code == 200
    assert (
        anon.post(
            "/events", json={"name": "section.view", "section": "rating"}
        ).status_code
        == 200
    )
    assert (
        anon.post(
            "/events", json={"name": "auth.signup", "section": "rating"}
        ).status_code
        == 400
    )
    leaked = anon.post(
        "/events",
        json={"name": "page.view", "note": "ada.lovelace@example.test " + ("x" * 500)},
    )
    assert leaked.status_code == 422
    assert "ada.lovelace@example.test" not in leaked.text
    assert (
        anon.post(
            "/events", json={"name": "section.view", "section": "secret"}
        ).status_code
        == 400
    )

    _signup(client, "ada@example.test", "Northwind")
    assert client.post("/events", json={"name": "page.view"}).status_code == 200
    user_id = store._conn.execute("SELECT id FROM users").fetchone()["id"]
    assert client.delete("/me").status_code == 200

    rows = _rows(store)
    blob = "\n".join(props for _name, _user, props in rows)
    assert "ada.lovelace@example.test" not in blob
    assert "secret" not in blob
    assert user_id not in {user for _name, user, _props in rows}
    assert [
        name for name, user, _props in rows if name == "page.view" and user is None
    ] == ["page.view"]
    assert ("account.delete", None) in {(name, user) for name, user, _props in rows}
    assert "auth.signup" not in {name for name, _user, _props in rows}


def test_event_beacon_is_rate_limited(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("resume_ab.api.EVENTS_PER_ADDRESS", Rule("events-test", 2, 60))
    client, _store = _open(tmp_path)
    assert client.post("/events", json={"name": "page.view"}).status_code == 200
    assert client.post("/events", json={"name": "page.view"}).status_code == 200
    limited = client.post("/events", json={"name": "page.view"})
    assert limited.status_code == 429
    assert limited.headers["retry-after"]
    assert EVENTS_PER_ADDRESS.limit == 2000


def test_summary_requires_the_token_and_omits_identifiers(tmp_path: Path, caplog):
    client, store = _open(tmp_path, token=TOKEN)
    _signup(client, "ada@example.test", "Northwind")
    user_id = store._conn.execute("SELECT id FROM users").fetchone()["id"]
    missing = client.get("/analytics")
    wrong = client.get("/analytics", headers={"Authorization": "Bearer not-the-token"})
    assert missing.status_code == 404
    assert wrong.status_code == 404
    assert missing.json() == wrong.json()

    with caplog.at_level(logging.INFO, logger="resume_ab.access"):
        hidden = client.get("/analytics", params={"token": "super-secret-value"})
    assert hidden.status_code == 404
    assert "super-secret-value" not in caplog.text

    response = client.get(
        "/analytics?days=30", headers={"Authorization": f"Bearer {TOKEN}"}
    )
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert body["days"] == 30
    assert body["totals"]["auth.signup"] == 1
    assert body["signupsByDiscipline"] == {"software": 1}
    assert "requests" in body
    assert user_id not in response.text
    assert "ada@example.test" not in response.text
    assert all(item["path"] != "/health" for item in body["requests"])


def test_the_first_slow_sample_counts_when_the_clock_just_started():
    stats = RequestStats(slow_gap_seconds=60)
    assert stats.take_slow_sample(now=1.0) is True
    assert stats.take_slow_sample(now=30.0) is False
    assert stats.take_slow_sample(now=61.0) is True


def test_slow_version_reads_are_sampled(tmp_path: Path, monkeypatch, caplog):
    monkeypatch.setattr("resume_ab.api.SLOW_VERSIONS_MS", 0)
    client, store = _open(tmp_path)
    assert SLOW_VERSIONS_MS == 500
    with caplog.at_level(logging.WARNING, logger="resume_ab.access"):
        assert client.get("/health").status_code == 200
        assert client.get("/versions").status_code == 200
        assert client.get("/versions").status_code == 200
    assert caplog.text.count("slow GET /versions 200") == 2
    assert "/health" not in caplog.text
    slow = [props for name, _user, props in _rows(store) if name == "request.slow"]
    assert len(slow) == 1
    assert "age_ms" in json.loads(slow[0])


def test_access_log_redacts_hex_ids(tmp_path: Path, caplog):
    client, _store = _open(tmp_path)
    resume_id = "0123456789abcdef0123456789abcdef"
    with caplog.at_level(logging.INFO, logger="resume_ab.access"):
        response = client.get(f"/no-such/{resume_id}")
    assert response.status_code == 404
    assert resume_id not in caplog.text
    assert "GET /no-such/:id 404" in caplog.text
    caplog.clear()
    emailed = client.get("/no-such/ada@example.test")
    assert emailed.status_code == 404
    assert "ada@example.test" not in caplog.text
    assert "example.test" not in caplog.text


def test_old_events_and_overflow_are_pruned(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("resume_ab.store._EVENT_KEEP_ROWS", 2)
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.record_event("page.view", user_id=None, props={})
    store._conn.execute("UPDATE events SET at = '2020-01-01T00:00:00+00:00'")
    store._conn.commit()
    store.record_event("page.view", user_id=None, props={})
    assert _rows(store) == [("page.view", None, "{}")]
    store.record_event("section.view", user_id=None, props={"section": "lab"})
    store.record_event("auth.logout", user_id=None, props={})
    names = [name for name, _user, _props in _rows(store)]
    assert names == ["section.view", "auth.logout"]
    assert _EVENT_KEEP_ROWS == 100_000


def test_summary_of_a_database_without_the_table(tmp_path: Path):
    import sqlite3

    database = tmp_path / "empty.db"
    conn = sqlite3.connect(database)
    conn.row_factory = sqlite3.Row
    summary = summarize(conn, days=0)
    conn.close()
    assert summary["days"] == 1
    assert summary["totals"] == {}
    assert summary["placements"]["medianAgeMs"] is None


def test_cli_reads_the_database_and_reports_a_missing_one(
    tmp_path: Path, monkeypatch, capsys
):
    monkeypatch.setenv("LADDER_DATA", str(tmp_path / "missing"))
    with pytest.raises(SystemExit):
        main([])
    assert "No database" in capsys.readouterr().err

    store = Store(tmp_path / "data" / "ladder.db", tmp_path / "data" / "blobs")
    store.record_event("page.view", user_id=None, props={})
    store.close()
    monkeypatch.setenv("LADDER_DATA", str(tmp_path / "data"))
    main(["--days", "7"])
    captured = capsys.readouterr()
    body = json.loads(captured.out)
    assert body["totals"]["page.view"] == 1
    assert "GET /analytics" in captured.err


def test_a_short_token_leaves_the_summary_off(tmp_path: Path, monkeypatch, caplog):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LADDER_DATA", str(tmp_path / "data"))
    monkeypatch.setenv("LADDER_ANALYTICS_TOKEN", "too-short")
    with caplog.at_level(logging.WARNING, logger="resume_ab"):
        app = __import__(
            "resume_ab.api", fromlist=["build_default_app"]
        ).build_default_app()
    assert "shorter than 16 characters" in caplog.text
    assert analytics_token_from_env() is None
    client = TestClient(app)
    assert (
        client.get(
            "/analytics", headers={"Authorization": "Bearer too-short"}
        ).status_code
        == 404
    )


def test_process_logging_installs_one_handler_outside_pytest(monkeypatch):
    logger = logging.getLogger("resume_ab")
    access = logging.getLogger("resume_ab.access")
    level = logger.level
    access_level = access.level
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    try:
        configure_process_logging()
        configure_process_logging()
        installed = [
            handler for handler in logger.handlers if getattr(handler, "_ladder", False)
        ]
        assert len(installed) == 1
        assert logger.level == logging.INFO
    finally:
        logger.handlers = [
            handler
            for handler in logger.handlers
            if not getattr(handler, "_ladder", False)
        ]
        logger.setLevel(level)
        access.setLevel(access_level)
