"""Bradley–Terry ratings on the Elo scale, fit to every matchup at once."""

from __future__ import annotations

import math

ELO_CENTER = 1000.0
ELO_SCALE = 400.0  # a 400-point gap means 10-to-1 odds
PRIOR_SD = 400.0  # Elo points; keeps a resume that wins every matchup at p=1.0 finite

Observation = tuple[int, int, float]  # (left, right, P(left beats right))


def elo_after(base: float, probability: float) -> float:
    """The rating that beats a ``base``-rated résumé with ``probability``, kept within 2–98%."""
    clipped = min(0.98, max(0.02, probability))
    return base + ELO_SCALE * math.log10(clipped / (1 - clipped))


def fit_elo(
    count: int,
    observations: list[Observation],
    *,
    center: float = ELO_CENTER,
    scale: float = ELO_SCALE,
    prior_sd: float = PRIOR_SD,
    tolerance: float = 1e-9,
    max_steps: int = 100_000,
    start: list[float] | None = None,
) -> list[float]:
    """Ratings for players ``0..count-1`` that best explain the soft outcomes in ``observations``.

    Minimizes cross-entropy plus a Gaussian prior centered on ``center``, so the ratings
    average exactly ``center``. The objective is strictly convex, so ``start`` (last fit's
    ratings) only changes how fast the answer is reached, not the answer.
    """
    if count < 1:
        raise ValueError(f"need at least one player to rate, got {count}")
    if start is not None and len(start) != count:
        raise ValueError(f"start has {len(start)} ratings for {count} players")

    k = math.log(10) / scale
    precision = 1 / (prior_sd * k) ** 2
    degree = [0] * count
    for left, right, _ in observations:
        degree[left] += 1
        degree[right] += 1
    # Each player's step is 1 / (an upper bound on its own curvature). The diagonal matrix
    # of those bounds dominates the Hessian (diagonally dominant difference), so every step
    # still lowers the loss, and an anchor with hundreds of games no longer forces a tiny
    # step on a résumé with eight.
    step = [1 / (d / 2 + precision) for d in degree]

    # Ratings in natural-log-odds units, relative to ``center``.
    strength = [0.0] * count if start is None else [(elo - center) * k for elo in start]
    for _ in range(max_steps):
        gradient = [-precision * s for s in strength]
        for left, right, p in observations:
            residual = p - 1 / (1 + math.exp(strength[right] - strength[left]))
            gradient[left] += residual
            gradient[right] -= residual
        strength = [s + h * g for s, h, g in zip(strength, step, gradient)]
        if max(abs(g) for g in gradient) < tolerance:
            break

    return [center + s / k for s in strength]
