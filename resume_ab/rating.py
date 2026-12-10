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


# One comparison is a noisy Elo. Keep each quality inside this band of the headline
# so a confident answer cannot sit hundreds of points above the résumé.
CATEGORY_CAP = 200.0


def category_center(
    overall_elo: float | None, overall_placed: bool, field_elo: float | None
) -> float:
    """Elo the six qualities are centered on.

    The questions name no major, so a placed overall ladder is the headline.
    The major Elo stands in until that ladder has a rating.
    """
    if overall_placed and overall_elo is not None:
        return overall_elo
    if field_elo is not None:
        return field_elo
    if overall_elo is not None:
        return overall_elo
    return ELO_CENTER


def pin_category_scores(center: float, residuals: dict[str, float]) -> dict[str, float]:
    """Put residuals on ``center``, each inside ±``CATEGORY_CAP``, mean on ``center``."""
    if not residuals:
        return {}
    values = {key: float(value) for key, value in residuals.items()}
    for _ in range(32):
        mean = sum(values.values()) / len(values)
        centered = {key: value - mean for key, value in values.items()}
        clipped = {
            key: min(CATEGORY_CAP, max(-CATEGORY_CAP, value))
            for key, value in centered.items()
        }
        values = clipped
        if all(abs(clipped[key] - centered[key]) <= 1e-9 for key in clipped):
            break
    return {
        key: center + min(CATEGORY_CAP, max(-CATEGORY_CAP, value))
        for key, value in values.items()
    }


def category_scores_from(
    center: float, probabilities: dict[str, float]
) -> dict[str, float]:
    """Quality Elos whose average is ``center``.

    Distance from ``center`` is how that quality's win probability differed
    from the other five. The part they share is already in the headline.
    """
    if not probabilities:
        return {}
    strengths = {
        key: elo_after(0.0, probability) for key, probability in probabilities.items()
    }
    mean = sum(strengths.values()) / len(strengths)
    return pin_category_scores(
        center, {key: value - mean for key, value in strengths.items()}
    )


def advance_category_scores(
    center: float, prior: dict[str, float], probabilities: dict[str, float]
) -> dict[str, float]:
    """Move each quality off ``prior``, then pin the average back to ``center``."""
    if not probabilities:
        return {}
    updated = {
        key: elo_after(prior.get(key, center), probability)
        for key, probability in probabilities.items()
    }
    mean = sum(updated.values()) / len(updated)
    return pin_category_scores(
        center, {key: value - mean for key, value in updated.items()}
    )


def shown_category_scores(center: float, scores: dict[str, float]) -> dict[str, float]:
    """Recenter stored qualities on ``center`` and keep them inside the cap.

    Rows scored before this calibration, and rows whose comparison was not
    cached, still display as a breakdown of the headline.
    """
    if not scores:
        return {}
    mean = sum(scores.values()) / len(scores)
    return pin_category_scores(
        center, {key: value - mean for key, value in scores.items()}
    )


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
