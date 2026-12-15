"""Interrupt the publish-to-rating path and reopen the same database."""

import sqlite3

import pytest

from resume_ab.api import create_app
from resume_ab.cohort import OVERALL_POOL, field_pool
from resume_ab.place import EARLY_STOP_AFTER, place_resume
from resume_ab.store import Store
from tests.fakes import ScriptedJudge
from tests.test_api import _add, _store_with_user

MAJOR = field_pool("software")


def _published(tmp_path, mode="upload"):
    store, user = _store_with_user(tmp_path)
    user = store.update_user(
        user.id, name_on_resume=user.name_on_resume, company=None, discipline="software"
    )
    resume, _ = _add(store, user, "work history", published=mode == "upload")
    if mode != "upload":
        assert not store.incomplete_jobs()
        if mode == "draft":
            store.publish(user.id, resume.id)
        else:
            _add(store, user, "work history", published=True)
    return store, resume.id


@pytest.mark.parametrize("mode", ["upload", "draft", "upload-existing-draft"])
def test_publication_survives_stop_before_dispatch(tmp_path, mode):
    store, resume_id = _published(tmp_path, mode)
    store.close()
    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    assert set(store.incomplete_jobs()) == {
        (resume_id, OVERALL_POOL),
        (resume_id, MAJOR),
    }
    create_app(store, ScriptedJudge(), resume_jobs=True, sync=True)
    assert not store.incomplete_jobs()
    assert all(m.status == "rated" for m in store.memberships_for(resume_id).values())
    assert len(store.category_scores(resume_id)) == 6


def test_publication_rolls_back_if_second_job_cannot_be_created(tmp_path):
    store, user = _store_with_user(tmp_path)
    user.discipline = "software"
    store._conn.executescript("""
        CREATE TRIGGER fail_major BEFORE INSERT ON memberships
        WHEN NEW.pool_id = 'field:software'
        BEGIN SELECT RAISE(ABORT, 'interrupted'); END;
    """)
    with pytest.raises(sqlite3.IntegrityError):
        _add(store, user, "work history", published=True)
    assert not store.list_published(user.id)
    assert not store.incomplete_jobs()


class ProcessStopped(BaseException):
    pass


@pytest.mark.parametrize("interrupt", ["mid-play", "last-match", "categories"])
def test_resume_order_and_early_stop_survive_process_loss(
    tmp_path, interrupt, monkeypatch
):
    store, resume_id = _published(tmp_path)
    place_resume(store, ScriptedJudge(), resume_id, OVERALL_POOL)

    class InterruptJudge(ScriptedJudge):
        def compare(self, *args, categories=False, **kwargs):
            if (interrupt == "mid-play" and len(self.calls) == 2) or categories:
                raise ProcessStopped
            return super().compare(*args, categories=categories, **kwargs)

    refit = store.refit

    def stop_before_fit(pool):
        if len(store.played_with(pool, resume_id)) == EARLY_STOP_AFTER:
            raise ProcessStopped
        refit(pool)

    if interrupt == "last-match":
        monkeypatch.setattr(store, "refit", stop_before_fit)
    with pytest.raises(ProcessStopped):
        place_resume(store, InterruptJudge(), resume_id, MAJOR)
    plan = store.placement_plan(resume_id, MAJOR)
    assert plan == [] if interrupt == "categories" else len(plan) == 8
    store.close()

    store = Store(tmp_path / "ladder.db", tmp_path / "blobs")
    judge = ScriptedJudge()
    create_app(store, judge, resume_jobs=True, sync=True)
    played = [other for other, _ in store.match_outcomes(MAJOR, resume_id)]
    assert len(played) == EARLY_STOP_AFTER
    if plan:
        assert played == plan[:EARLY_STOP_AFTER]
    assert len(judge.calls) == (3 if interrupt == "mid-play" else 1)
    assert judge.calls[-1][2] and len(store.category_scores(resume_id)) == 6
    assert store.memberships_for(resume_id)[MAJOR].status == "rated"
    assert store.placement_plan(resume_id, MAJOR) is None
