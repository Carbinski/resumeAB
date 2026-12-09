import math
import random

import pytest

from resume_ab.rating import ELO_CENTER, elo_after, fit_elo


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


def test_elo_after_is_clipped_to_two_and_ninety_eight_percent():
    assert elo_after(1000, 0.5) == pytest.approx(1000)
    assert elo_after(1000, 1.0) == pytest.approx(elo_after(1000, 0.98))
    assert elo_after(1000, 0.0) == pytest.approx(elo_after(1000, 0.02))
    assert elo_after(1000, 10 / 11) == pytest.approx(1400)
