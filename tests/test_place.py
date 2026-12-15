import pytest

from resume_ab.cohort import MATCH_BUDGET
from resume_ab.place import EARLY_STOP_AFTER, place_resume, select_category_anchor
from resume_ab.schedule import Candidate
from tests.fakes import ScriptedJudge
from tests.test_api import _add, _store_with_user


def _anchors(elo: float = 1000) -> list[Candidate]:
    return [Candidate(id=f"a{slot}", elo=elo, anchor_slot=slot) for slot in range(10)]


def test_nearest_anchor_is_the_category_opponent_without_match_outcomes():
    anchors = _anchors(1000)
    anchors[2] = Candidate("a2", 1100, 2)
    chosen = select_category_anchor(anchors, 1090)
    assert chosen is not None
    assert chosen.id == "a2"


def test_a_far_resume_still_uses_the_nearest_anchor():
    anchors = [
        Candidate(id=f"a{slot}", elo=700 + slot * 20, anchor_slot=slot)
        for slot in range(9)
    ]
    anchors.append(Candidate("a9", 1500, 9))
    chosen = select_category_anchor(anchors, 1200)
    assert chosen is not None
    assert chosen.id == "a9"


def test_equal_elos_prefer_the_stronger_slot():
    chosen = select_category_anchor(_anchors(), 1000)
    assert chosen is not None
    assert chosen.anchor_slot == 9


def test_category_anchor_is_the_calibration_resume_it_nearly_tied():
    anchors = _anchors()
    outcomes = [(f"a{slot}", 0.9 if slot < 9 else 0.51) for slot in range(10)]
    chosen = select_category_anchor(anchors, 1000, outcomes)
    assert chosen is not None
    assert chosen.anchor_slot == 9


def test_a_toss_up_beats_elo_distance():
    anchors = [
        Candidate("weak", elo=1000, anchor_slot=0),
        Candidate("strong", elo=1400, anchor_slot=9),
    ]
    chosen = select_category_anchor(anchors, 1000, [("weak", 0.97), ("strong", 0.52)])
    assert chosen is not None
    assert chosen.id == "strong"


def test_outcomes_against_other_resumes_fall_back_to_elo():
    anchors = _anchors()
    anchors[2] = Candidate("a2", 1100, 2)
    chosen = select_category_anchor(anchors, 1090, [("person", 0.5)])
    assert chosen is not None
    assert chosen.id == "a2"


@pytest.mark.parametrize("spread", [0, 50])
def test_stored_matches_include_both_extremes_and_a_peer_before_early_stop(
    tmp_path, spread
):
    store, user = _store_with_user(tmp_path)
    store.ensure_pool_anchors("overall")
    peer, _ = _add(store, user, "eligible peer", published=True)
    store.ensure_membership(peer.id, "overall", status="rated")
    target, _ = _add(store, user, "target", published=True)
    with store._conn:
        store._conn.execute(
            """UPDATE memberships SET elo = 1000 + ? *
                (SELECT anchor_slot FROM resumes WHERE id = resume_id)
               WHERE pool_id = 'overall' AND resume_id LIKE 'anchor-%'""",
            (spread,),
        )
    judge = ScriptedJudge()
    place_resume(store, judge, target.id, "overall")
    played = store.played_with("overall", target.id)
    assert len(played) == len(judge.calls) == EARLY_STOP_AFTER
    assert peer.id in played
    assert {0, 9} <= {store.get_resume(opponent).anchor_slot for opponent in played}


def test_skips_identical_text_and_replaces_disappearing_opponents(tmp_path):
    store, user = _store_with_user(tmp_path)
    store.ensure_pool_anchors("overall")
    peer, _ = _add(store, user, "gone", published=True)
    store.ensure_membership(peer.id, "overall")
    anchor = store.get_resume("anchor-intern-0")
    target, _ = _add(store, user, anchor.redacted_text, published=True)

    class AlternatingJudge(ScriptedJudge):
        def compare(self, *args, **kwargs):
            if not self.calls:
                store.delete_resume(user.id, peer.id)
            self.probability = 0.8 if len(self.calls) % 2 else 0.2
            return super().compare(*args, **kwargs)

    judge = AlternatingJudge()
    place_resume(store, judge, target.id, "overall")
    played = store.played_with("overall", target.id)
    assert len(played) == len(judge.calls) == MATCH_BUDGET
    assert played.isdisjoint({peer.id, anchor.id})
    assert all(left != right and right != "gone" for left, right, _ in judge.calls)
