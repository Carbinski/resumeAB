from resume_ab.place import select_category_anchor
from resume_ab.schedule import Candidate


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
