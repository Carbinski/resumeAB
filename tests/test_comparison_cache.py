from concurrent.futures import Future, ThreadPoolExecutor
from threading import Event

import pytest

from resume_ab.budget import BudgetedJudge
from resume_ab.compare import aggregate_categories, aggregate_result
from resume_ab.place import run_compare
from resume_ab.store import Store
from tests.fakes import ScriptedJudge


@pytest.fixture
def pair(tmp_path):
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    store.seed_anchors()
    yield (
        store,
        store.get_resume("anchor-intern-0"),
        store.get_resume("anchor-intern-1"),
    )
    store.close()


def compare(store, judge, a, b, categories):
    return run_compare(
        store,
        judge,
        a,
        b,
        role_description=None,
        pool_key="overall",
        categories=categories,
    )


@pytest.mark.parametrize("lab_first", [True, False])
@pytest.mark.parametrize("legacy", [True, False])
def test_overall_cache_only_reuses_equivalent_questions(pair, lab_first, legacy):
    store, a, b = pair
    judge = ScriptedJudge()
    first, hit = compare(store, judge, a, b, lab_first)
    assert not hit
    if legacy:
        with store._conn:
            store._conn.execute("UPDATE comparisons SET pool_key='overall'")
    second, hit = compare(store, judge, b, a, not lab_first)
    assert not hit
    lab, placement = (first, second) if lab_first else (second, first)
    assert len(aggregate_categories(lab)) == 6
    assert not aggregate_categories(placement)
    for original, left, right, categories in (
        (first, b, a, lab_first),
        (second, a, b, not lab_first),
    ):
        reverse, hit = compare(store, judge, left, right, categories)
        assert hit and reverse.first == original.second
        assert aggregate_result(reverse) == pytest.approx(
            1 - aggregate_result(original)
        )
    assert len(judge.calls) == 2


@pytest.mark.parametrize("fail", [False, True])
def test_concurrent_reversed_calls_share_one_judgment(pair, monkeypatch, fail):
    store, a, b = pair
    entered, waiting = Event(), Event()

    class NotifyingFuture(Future):
        def result(self, timeout=None):
            waiting.set()
            return super().result(timeout)

    monkeypatch.setattr("resume_ab.store.Future", NotifyingFuture)

    class GatedJudge(ScriptedJudge):
        def compare(self, *args, **kwargs):
            entered.set()
            assert waiting.wait(5)
            if fail:
                raise TimeoutError("judge timeout")
            return super().compare(*args, **kwargs)

    judge = BudgetedJudge(GatedJudge(), 2, store=store)
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(compare, store, judge, a, b, True)
        assert entered.wait(5)
        second = pool.submit(compare, store, judge, b, a, True)
        if fail:
            for request in (first, second):
                with pytest.raises(TimeoutError, match="judge timeout"):
                    request.result()
        else:
            forward, hit = first.result()
            reverse, reused = second.result()
            assert not hit and reused
            assert forward.first == reverse.second
    retry = BudgetedJudge(ScriptedJudge(), 2, store=store)
    assert retry.used() == 1
    _, hit = compare(store, retry, b, a, True)
    assert hit == (not fail)
    assert retry.used() == (2 if fail else 1)
