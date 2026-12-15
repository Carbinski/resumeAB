from itertools import count
from pathlib import Path
from types import SimpleNamespace

import pytest

from resume_ab.api import create_app
from resume_ab.placement_queue import PlacementQueue
from tests.fakes import ScriptedJudge
from tests.test_api import RESUME, _add, _store_with_user


def test_fifo_deduplicates_waiting_and_running_pairs_and_releases_on_failure(
    monkeypatch,
):
    clock = iter([10.0, 20.0, 30.0, 40.0])
    monkeypatch.setattr(
        "resume_ab.placement_queue.time", SimpleNamespace(perf_counter=clock.__next__)
    )
    calls = []

    def run(resume_id, pool_id, queued_at):
        calls.append((resume_id, pool_id, queued_at))
        if len(calls) == 1:
            queue.spawn("a", "overall")
            queue.spawn("a", "field:software")
            queue.spawn("b", "overall")
            queue.spawn("a", "field:software")
            raise RuntimeError("failed job")

    queue = PlacementQueue(run, limit=1, sync=True)
    with pytest.raises(RuntimeError, match="failed job"):
        queue.spawn("a", "overall")
    queue.spawn("a", "overall")
    assert calls == [
        ("a", "overall", 10.0),
        ("a", "field:software", 20.0),
        ("b", "overall", 30.0),
        ("a", "overall", 40.0),
    ]


def test_restart_recovers_placing_and_provisional_and_counts_judge_errors(
    tmp_path: Path,
):
    class FailingFieldJudge(ScriptedJudge):
        def compare(self, left, right, role_description, *, categories=False):
            if role_description:
                raise RuntimeError("fake failure")
            return super().compare(left, right, role_description, categories=categories)

    store, user = _store_with_user(tmp_path)
    resume, _ = _add(store, user, RESUME, published=True)
    store.ensure_membership(resume.id, "overall")
    store.ensure_membership(resume.id, "field:software", status="provisional")
    judge = FailingFieldJudge()
    create_app(store, judge, sync=True)
    assert len(store.incomplete_jobs()) == 2
    assert not judge.calls

    create_app(store, judge, resume_jobs=True, sync=True, max_placements=1)
    assert not store.incomplete_jobs()
    summary = store.analytics_summary(7)
    assert summary["judgeErrors"] == {"placement": 1}
    assert summary["placements"]["byStatus"] == {"rated": 1, "error": 1}


def test_placement_age_includes_wait_and_execution_includes_all_refits(
    tmp_path: Path, monkeypatch
):
    store, user = _store_with_user(tmp_path)
    resume, _ = _add(store, user, RESUME, published=True)
    store.ensure_membership(resume.id, "overall")
    judge = ScriptedJudge()
    # Enqueue at 10s, start at 12s, finish at 15s. Each refit takes 10ms.
    for module, ticks in (
        ("placement_queue", iter([10.0])),
        ("api", iter([12.0, 15.0])),
        ("analytics", count(12.0, 0.01)),
    ):
        monkeypatch.setattr(
            f"resume_ab.{module}.time", SimpleNamespace(perf_counter=ticks.__next__)
        )
    create_app(store, judge, resume_jobs=True, sync=True)
    placements = store.analytics_summary(7)["placements"]
    assert placements["medianQueueMs"] == 2_000
    assert placements["medianExecutionMs"] == 3_000
    assert placements["medianAgeMs"] == 5_000
    assert placements["medianRefitMs"] == 10 * (len(judge.calls) + 1)
