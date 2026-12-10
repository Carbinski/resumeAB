import math
import random

import pytest

from resume_ab.categories import PROMPTS
from resume_ab.rating import (
    CATEGORY_CAP,
    ELO_CENTER,
    advance_category_scores,
    category_scores_from,
    elo_after,
    fit_elo,
)

_CATEGORY_IDS = [category_id for category_id, _prompt in PROMPTS]


def _pool(people: int, seed: int = 3):
    """Ten anchors that every résumé plays, like a real level pool."""
    rng = random.Random(seed)
    count = 10 + people
    truth = [rng.gauss(0, 1.2) for _ in range(count)]
    observations = []
    for person in range(10, count):
        opponents = rng.sample(range(10), 4) + rng.sample(
            range(10, count), min(4, person - 10)
        )
        for opponent in opponents:
            p = 1 / (1 + math.exp(truth[opponent] - truth[person]))
            observations.append((person, opponent, min(0.99, max(0.01, p))))
    return count, observations


def _gradient(ratings, observations, *, scale=400.0, prior_sd=400.0):
    k = math.log(10) / scale
    precision = 1 / (prior_sd * k) ** 2
    strength = [(elo - ELO_CENTER) * k for elo in ratings]
    gradient = [-precision * s for s in strength]
    for left, right, p in observations:
        residual = p - 1 / (1 + math.exp(strength[right] - strength[left]))
        gradient[left] += residual
        gradient[right] -= residual
    return gradient


def test_fit_reaches_the_optimum_when_anchors_have_many_more_games():
    count, observations = _pool(120)
    ratings = fit_elo(count, observations)
    assert max(abs(g) for g in _gradient(ratings, observations)) < 1e-6
    assert sum(ratings) / count == pytest.approx(ELO_CENTER, abs=1e-6)


def test_a_warm_start_lands_on_the_same_ratings():
    count, observations = _pool(60)
    cold = fit_elo(count, observations)
    earlier = fit_elo(count, observations[:-8])
    warm = fit_elo(count, observations, start=earlier)
    assert warm == pytest.approx(cold, abs=1e-5)


def test_a_start_of_the_wrong_length_is_refused():
    with pytest.raises(ValueError):
        fit_elo(3, [(0, 1, 0.6)], start=[1000.0, 1000.0])


def test_equal_category_probabilities_sit_on_the_headline():
    scores = category_scores_from(
        1200, {category_id: 0.7 for category_id in _CATEGORY_IDS}
    )
    assert set(scores) == set(_CATEGORY_IDS)
    for score in scores.values():
        assert score == pytest.approx(1200)


def test_one_stronger_quality_stays_inside_the_cap():
    probabilities = {category_id: 0.5 for category_id in _CATEGORY_IDS}
    probabilities["impact"] = 0.8
    scores = category_scores_from(1100, probabilities)
    assert sum(scores.values()) / len(scores) == pytest.approx(1100)
    assert scores["impact"] == pytest.approx(1100 + CATEGORY_CAP)
    assert all(
        1100 - CATEGORY_CAP <= score <= 1100 + CATEGORY_CAP for score in scores.values()
    )


def test_a_near_certain_quality_stays_inside_the_cap():
    probabilities = {category_id: 0.5 for category_id in _CATEGORY_IDS}
    probabilities["clarity"] = 0.98
    scores = category_scores_from(1100, probabilities)
    assert sum(scores.values()) / len(scores) == pytest.approx(1100)
    assert scores["clarity"] == pytest.approx(1100 + CATEGORY_CAP)
    assert max(scores.values()) - min(scores.values()) <= 2 * CATEGORY_CAP


def test_a_later_version_keeps_a_gap_and_pins_the_average():
    prior = {category_id: 1100.0 for category_id in _CATEGORY_IDS}
    prior["impact"] = 1200.0
    scores = advance_category_scores(
        1300, prior, {category_id: 0.5 for category_id in _CATEGORY_IDS}
    )
    assert sum(scores.values()) / len(scores) == pytest.approx(1300)
    assert scores["impact"] - scores["depth"] == pytest.approx(100)
    assert all(abs(score - 1300) <= CATEGORY_CAP for score in scores.values())


def test_elo_after_is_clipped_to_two_and_ninety_eight_percent():
    assert elo_after(1000, 0.5) == pytest.approx(1000)
    assert elo_after(1000, 1.0) == pytest.approx(elo_after(1000, 0.98))
    assert elo_after(1000, 0.0) == pytest.approx(elo_after(1000, 0.02))
    assert elo_after(1000, 10 / 11) == pytest.approx(1400)
