"""The daily ceiling on judge comparisons."""

import logging
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event

import pytest
from fastapi.testclient import TestClient

from resume_ab.api import create_app
from resume_ab.budget import (
    DAY_SECONDS,
    SPENT_MESSAGE,
    BudgetedJudge,
    JudgeBudgetSpent,
    daily_comparisons,
)
from resume_ab.load import Document
from resume_ab.store import SCHEMA, Store
from tests.fakes import ScriptedJudge
from tests.test_security import RESUME, SECOND, _signup, _upload


class Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def _compare(judge: BudgetedJudge) -> None:
    judge.compare(Document("left", "plain"), Document("right", "plain"), None)


def test_the_budget_refuses_past_the_ceiling_until_a_day_has_passed(caplog):
    clock = Clock()
    inner = ScriptedJudge()
    judge = BudgetedJudge(inner, 5, clock=clock)

    with caplog.at_level(logging.WARNING, logger="resume_ab"):
        for _ in range(5):
            _compare(judge)
            clock.now += 60
        assert "4 of 5 daily judge comparisons are used" in caplog.text
        for _ in range(2):
            try:
                _compare(judge)
            except JudgeBudgetSpent as error:
                assert str(error) == SPENT_MESSAGE
                assert error.retry_after == DAY_SECONDS - 5 * 60
            else:
                raise AssertionError("the sixth comparison should be refused")
    assert len(inner.calls) == 5
    assert caplog.text.count("daily judge budget is spent") == 1

    clock.now = 1_000_000.0 + DAY_SECONDS + 1
    _compare(judge)
    assert len(inner.calls) == 6
    assert judge.used() == 5


def test_earlier_comparisons_count_and_old_ones_do_not():
    clock = Clock()
    earlier = [clock.now - DAY_SECONDS - 10, clock.now - 3600, clock.now - 60]
    judge = BudgetedJudge(ScriptedJudge(), 3, already=earlier, clock=clock)
    assert judge.used() == 2
    _compare(judge)
    try:
        _compare(judge)
    except JudgeBudgetSpent as error:
        assert error.retry_after == DAY_SECONDS - 3600
    else:
        raise AssertionError("the budget should be spent")


def test_the_ceiling_reads_the_environment(monkeypatch):
    monkeypatch.delenv("LADDER_DAILY_COMPARISONS", raising=False)
    assert daily_comparisons() == 2500
    for raw, expected in (
        ("400", 400),
        ("0", 0),
        ("-3", 2500),
        ("lots", 2500),
        (" ", 2500),
    ):
        monkeypatch.setenv("LADDER_DAILY_COMPARISONS", raw)
        assert daily_comparisons() == expected


def test_a_spent_budget_gives_people_a_clear_answer(tmp_path: Path):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    judge = BudgetedJudge(ScriptedJudge(), 1)
    client = TestClient(create_app(store, judge, sync=True))
    _signup(client)
    first = _upload(client, "one.txt", RESUME, draft="true")
    second = _upload(client, "two.txt", SECOND, draft="true")

    body = {"aId": first["id"], "bId": second["id"], "role": "overall"}
    assert client.post("/compare", json=body).status_code == 200
    refused = client.post("/compare", json={**body, "role": "mechanical"})
    assert refused.status_code == 503
    assert refused.json()["detail"] == SPENT_MESSAGE
    assert int(refused.headers["retry-after"]) > 0
    # A pair the judge already scored is served from the cache.
    assert (
        client.post(
            "/compare", json={**body, "aId": second["id"], "bId": first["id"]}
        ).status_code
        == 200
    )

    published = client.post(f"/versions/{first['id']}/publish").json()
    assert published["standing"] == {
        **published["standing"],
        "status": "error",
        "message": SPENT_MESSAGE,
    }


def test_the_default_app_counts_comparisons_from_before_a_restart(
    tmp_path: Path, monkeypatch
):
    from resume_ab.api import build_default_app

    data = tmp_path / "data"
    data.mkdir()
    # Simulate the previous release: successful cache entries were its only ledger.
    legacy = sqlite3.connect(data / "ladder.db")
    legacy.executescript(SCHEMA)
    now = datetime.now(timezone.utc)
    with legacy:
        for age in (0, 2):
            legacy.execute(
                "INSERT INTO comparisons VALUES ('overall', ?, 'b', '{}', ?)",
                (str(age), (now - timedelta(days=age)).isoformat()),
            )
    legacy.close()

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LADDER_DATA", str(data))
    monkeypatch.setenv("LADDER_DAILY_COMPARISONS", "10")
    judge = build_default_app().state.judge
    assert isinstance(judge, BudgetedJudge)
    assert (judge.per_day, judge.used()) == (10, 1)
    assert build_default_app().state.judge.used() == 1

    monkeypatch.setenv("LADDER_DAILY_COMPARISONS", "0")
    assert not isinstance(build_default_app().state.judge, BudgetedJudge)


def test_reservation_survives_failure_and_restart_but_expires(tmp_path):
    clock = Clock()
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    entered, release = Event(), Event()

    class TimeoutJudge(ScriptedJudge):
        def compare(self, *args, **kwargs):
            entered.set()
            assert release.wait(5)
            raise TimeoutError

    judge = BudgetedJudge(TimeoutJudge(), 1, store=store, clock=clock)
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(_compare, judge)
        try:
            assert entered.wait(5)
            assert store.judge_attempts(0) == [clock.now]
            with pytest.raises(JudgeBudgetSpent):
                _compare(judge)
        finally:
            release.set()
        with pytest.raises(TimeoutError):
            first.result()
    store.close()

    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    judge = BudgetedJudge(ScriptedJudge(), 1, store=store, clock=clock)
    with pytest.raises(JudgeBudgetSpent):
        _compare(judge)
    clock.now += DAY_SECONDS
    _compare(judge)
    assert store.judge_attempts(0) == [clock.now]
