from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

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


def test_concurrent_reversed_calls_share_one_judgment(pair):
    store, a, b = pair
    entered, release = Event(), Event()

    class GatedJudge(ScriptedJudge):
        def compare(self, *args, **kwargs):
            entered.set()
            assert release.wait(5)
            return super().compare(*args, **kwargs)

    judge = GatedJudge()
    with ThreadPoolExecutor(2) as pool:
        first = pool.submit(compare, store, judge, a, b, True)
        assert entered.wait(5)
        second = pool.submit(compare, store, judge, b, a, True)
        # Unrelated database reads remain available while the judge is blocked.
        assert store.get_resume(a.id) == a
        release.set()
        forward, hit = first.result()
        reverse, reused = second.result()
    assert not hit and reused
    assert len(judge.calls) == 1
    assert forward.first == reverse.second
