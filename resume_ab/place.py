"""Play a capped set of matchups and turn them into a rating."""

from __future__ import annotations

import json
import logging

from resume_ab.analytics import track
from resume_ab.budget import JudgeBudgetSpent
from resume_ab.categories import FIELD_DESCRIPTIONS, PROMPTS
from resume_ab.cohort import FIELD_IDS, MATCH_BUDGET, OVERALL_POOL, field_pool
from resume_ab.compare import (
    CompareResult,
    OrderResult,
    aggregate_categories,
    aggregate_result,
)
from resume_ab.judge import Judge
from resume_ab.load import Document
from resume_ab.rating import (
    advance_category_scores,
    category_center,
    category_scores_from,
)
from resume_ab.schedule import Candidate, select_opponents
from resume_ab.store import Resume, Store

log = logging.getLogger(__name__)

_TEXT_GONE = "This résumé's text is no longer stored."

EARLY_STOP_GAP = 0.08
EARLY_STOP_AFTER = 4
PROVISIONAL_AFTER = 2
_CATEGORY_POOL = "categories"
_PLACED = frozenset({"provisional", "rated"})


def description_for_pool(pool_id: str) -> str | None:
    """The judge prompt for a discipline pool. Other pools are unscoped."""
    prefix = "field:"
    if not pool_id.startswith(prefix):
        return None
    return FIELD_DESCRIPTIONS.get(pool_id[len(prefix) :])


def place_resume(store: Store, judge: Judge, resume_id: str, pool_id: str) -> None:
    """Rate ``resume_id`` inside ``pool_id``. Safe to call again: finished pairs are skipped."""
    resume = store.get_resume(resume_id)
    if resume is None or resume.redacted_text is None:
        store.set_status(resume_id, pool_id, "error", _TEXT_GONE)
        return

    role_description = description_for_pool(pool_id)
    store.ensure_pool_anchors(pool_id)
    if store.ensure_membership(resume_id, pool_id).status == "rated":
        return

    try:
        finished = _play(store, judge, resume_id, pool_id, role_description)
    except JudgeBudgetSpent as error:
        store.set_status(resume_id, pool_id, "error", str(error))
        track(store, "judge.error", user_id=resume.user_id, kind="budget")
        return
    except Exception as error:
        log.warning("placement failed for %s: %s", resume_id, type(error).__name__)
        # Client-visible placement errors stay generic so résumé text cannot leak.
        store.set_status(
            resume_id, pool_id, "error", "The judge could not score this résumé."
        )
        track(store, "judge.error", user_id=resume.user_id, kind="placement")
        return
    if not finished:
        store.set_status(resume_id, pool_id, "error", _TEXT_GONE)
        return

    if pool_id.startswith("field:"):
        try:
            score_categories(store, judge, resume_id, pool_id)
        except Exception as error:
            log.warning(
                "category scoring failed for %s: %s", resume_id, type(error).__name__
            )
            track(store, "judge.error", user_id=resume.user_id, kind="category")

    # Quality scores are part of this placement. The page stops polling once
    # the ladder is rated, so mark it rated only after those scores are stored
    # (or the attempt has failed). Doing it earlier leaves the anatomy panel
    # on "could not be loaded" until a refresh.
    store.set_status(resume_id, pool_id, "rated", None)


def score_categories(
    store: Store, judge: Judge, resume_id: str, pool_id: str | None = None
) -> None:
    """Quality scores for one published résumé.

    The six scores are a breakdown of the headline Elo: their average is that
    Elo, and each stays within 200 points of it. The first version is compared
    once with the calibration anchor it most nearly tied. Later versions move
    off the previous résumé's scores, then the average is pinned to the new
    headline.
    """
    resume = store.get_resume(resume_id)
    if resume is None or resume.user_id is None or resume.redacted_text is None:
        return
    if store.has_categories(resume_id):
        return

    previous = store.previous_published(resume.user_id, resume.created_at)
    if previous is not None and previous.redacted_text is not None:
        result, _ = run_compare(
            store,
            judge,
            resume,
            previous,
            role_description=None,
            pool_key=_CATEGORY_POOL,
            categories=True,
        )
        _store_categories(store, resume, result, store.category_scores(previous.id))
        return

    if pool_id is None:
        if resume.discipline not in FIELD_IDS:
            return
        pool_id = field_pool(resume.discipline)
    _score_against_anchor(store, judge, resume, pool_id)


def rescore_categories(store: Store) -> None:
    """Rebuild stored quality scores from cached comparisons. No judge calls.

    A version with no cached comparison keeps its rows. The page recenters
    those on the headline when it renders.
    """
    for user_id in store.published_owner_ids():
        try:
            _rescore_user(store, user_id)
        except Exception as error:
            log.warning("category rescore failed: %s", type(error).__name__)


def _rescore_user(store: Store, user_id: str) -> None:
    prior: dict[str, float] | None = None
    versions = store.list_published(user_id)
    for index, resume in enumerate(versions):
        previous = versions[index - 1] if index else None
        result = _cached_category_result(store, resume, previous)
        if result is None:
            stored = store.category_scores(resume.id)
            prior = stored or prior
            continue
        _store_categories(
            store,
            resume,
            result,
            prior if previous is not None else None,
        )
        prior = store.category_scores(resume.id) or prior


def _cached_category_result(
    store: Store, resume: Resume, previous: Resume | None
) -> CompareResult | None:
    """The categorized comparison that scored ``resume``, if it was cached."""
    opponent_sha = previous.content_sha256 if previous is not None else None
    for left_sha, right_sha, payload in store.comparisons_touching(
        _CATEGORY_POOL, resume.content_sha256
    ):
        if left_sha != resume.content_sha256:
            continue
        if opponent_sha is not None and right_sha != opponent_sha:
            continue
        return _load_result(payload)
    return None


def _store_categories(
    store: Store,
    resume: Resume,
    result: CompareResult,
    prior: dict[str, float] | None = None,
) -> None:
    probabilities = aggregate_categories(result)
    center = _center_for(store, resume)
    if prior:
        stored = advance_category_scores(center, prior, probabilities)
    else:
        stored = category_scores_from(center, probabilities)
    store.set_categories(resume.id, stored)


def _center_for(store: Store, resume: Resume) -> float:
    memberships = store.memberships_for(resume.id)
    overall = memberships.get(OVERALL_POOL)
    field = None
    if resume.discipline in FIELD_IDS:
        field = memberships.get(field_pool(resume.discipline))
    return category_center(
        overall.elo if overall is not None else None,
        overall is not None and overall.status in _PLACED,
        field.elo if field is not None else None,
    )


def _score_against_anchor(
    store: Store, judge: Judge, resume: Resume, pool_id: str
) -> None:
    membership = store.memberships_for(resume.id).get(pool_id)
    elo = membership.elo if membership is not None else 1000.0
    anchors = [
        candidate
        for candidate in store.candidates(pool_id, exclude_sha=resume.content_sha256)
        if candidate.anchor_slot is not None
    ]
    ordered = ordered_category_anchors(
        anchors, elo, store.match_outcomes(pool_id, resume.id)
    )
    anchor = _first_with_text(store, ordered)
    if anchor is None:
        raise ValueError("No calibration résumé is available for category scores.")
    result, _ = run_compare(
        store,
        judge,
        resume,
        anchor,
        role_description=None,
        pool_key=_CATEGORY_POOL,
        categories=True,
    )
    _store_categories(store, resume, result)


def _first_with_text(store: Store, ordered: list[Candidate]) -> Resume | None:
    for candidate in ordered:
        anchor = store.get_resume(candidate.id)
        if anchor is not None and anchor.redacted_text is not None:
            return anchor
    return None


def ordered_category_anchors(
    anchors: list[Candidate],
    elo: float,
    outcomes: list[tuple[str, float]] | None = None,
) -> list[Candidate]:
    """Calibration résumés, peer first.

    ``outcomes`` are ``(anchor_id, P(this résumé wins))`` from placement.
    While every anchor is still near 1000, Elo distance is noise and the
    match probability is what says which document was a peer. With no
    placement yet, the nearest Elo is the fallback, and a tie prefers the
    stronger slot.
    """
    ranked = [candidate for candidate in anchors if candidate.anchor_slot is not None]
    if not ranked:
        return []
    by_id = {candidate.id: candidate for candidate in ranked}
    played = [
        (by_id[anchor_id], probability)
        for anchor_id, probability in outcomes or ()
        if anchor_id in by_id
    ]
    if played:
        played.sort(key=_by_toss_up)
        return [candidate for candidate, _probability in played]
    ranked.sort(key=lambda candidate: _by_nearest(candidate, elo))
    return ranked


def select_category_anchor(
    anchors: list[Candidate],
    elo: float,
    outcomes: list[tuple[str, float]] | None = None,
) -> Candidate | None:
    """The anchor ``ordered_category_anchors`` would compare against."""
    ordered = ordered_category_anchors(anchors, elo, outcomes)
    return ordered[0] if ordered else None


def _by_toss_up(item: tuple[Candidate, float]) -> tuple[float, int, str]:
    candidate, probability = item
    return (abs(probability - 0.5), -(candidate.anchor_slot or 0), candidate.id)


def _by_nearest(candidate: Candidate, elo: float) -> tuple[float, int, str]:
    return (abs(candidate.elo - elo), -(candidate.anchor_slot or 0), candidate.id)


def run_compare(
    store: Store,
    judge: Judge,
    left: Resume,
    right: Resume,
    *,
    role_description: str | None,
    pool_key: str,
    categories: bool,
) -> tuple[CompareResult, bool]:
    """Return the result in caller order and whether this call reused a result."""
    if left.redacted_text is None or right.redacted_text is None:
        raise ValueError("That version's text has been removed.")
    # Only overall was shared by Lab and placement. Old entries can be
    # reused if the questions actually answered match the request.
    scope = pool_key
    if pool_key == OVERALL_POOL:
        scope = "lab:overall" if categories else "placement:overall"
    a, b = left.content_sha256, right.content_sha256
    keys = (scope, pool_key) if scope != pool_key else (scope,)
    with store.comparison_flight(scope, a, b):
        for key in keys:
            for x, y in ((a, b), (b, a)):
                cached = store.comparison_payload(key, x, y)
                if cached is None:
                    continue
                result = _load_result(cached)
                if key == OVERALL_POOL:
                    if categories and any(
                        name not in result.first.categories
                        or name not in result.second.categories
                        for name, _ in PROMPTS
                    ):
                        continue
                    if not categories and (
                        result.first.categories or result.second.categories
                    ):
                        continue
                if x != a:
                    result = CompareResult(first=result.second, second=result.first)
                return result, True

        result = judge.compare(
            Document(left.redacted_text, left.source_type or "plain"),
            Document(right.redacted_text, right.source_type or "plain"),
            role_description,
            categories=categories,
        )
        store.save_comparison(scope, a, b, _dump_result(result))
        return result, False


def _play(
    store: Store,
    judge: Judge,
    resume_id: str,
    pool_id: str,
    role_description: str | None,
) -> bool:
    """Play matchups until the budget or early stop. False when the résumé's text went away.

    Leaves the ladder at ``placing`` or ``provisional``. ``place_resume`` marks it
    rated after category scores are stored.
    """
    attempted: set[str] = set()
    scheduled = store.placement_plan(resume_id, pool_id)
    if scheduled == []:
        # The fit was committed, but category scoring or finalization was interrupted.
        return True

    while True:
        # Deleting a version mid-placement must stop its text reaching the judge.
        resume = store.get_resume(resume_id)
        if resume is None or resume.tombstoned or resume.redacted_text is None:
            return False
        membership = store.memberships_for(resume_id)[pool_id]
        outcomes = store.match_outcomes(pool_id, resume_id)
        already = {opponent for opponent, _ in outcomes}
        if len(already) >= PROVISIONAL_AFTER and membership.status == "placing":
            store.set_status(resume_id, pool_id, "provisional")
        recent = [p for _, p in outcomes[-3:]]
        if len(already) >= MATCH_BUDGET or (
            len(already) >= EARLY_STOP_AFTER
            and max(recent) - min(recent) <= EARLY_STOP_GAP
        ):
            break
        if not scheduled:
            scheduled = select_opponents(
                self_id=resume_id,
                self_elo=membership.elo,
                candidates=store.candidates(pool_id, exclude_sha=resume.content_sha256),
                already=already | attempted,
                limit=MATCH_BUDGET - len(already),
            )
            if not scheduled:
                break
            store.save_plan(resume_id, pool_id, scheduled)
        opponent_id = scheduled.pop(0)
        if opponent_id in already:
            continue
        attempted.add(opponent_id)
        opponent = store.get_resume(opponent_id)
        if opponent is None or opponent.redacted_text is None:
            continue
        result, _ = run_compare(
            store,
            judge,
            resume,
            opponent,
            role_description=role_description,
            pool_key=pool_id,
            categories=False,
        )
        probability = aggregate_result(result)
        store.save_match(
            pool_id=pool_id,
            left_id=resume.id,
            left_sha=resume.content_sha256,
            right_id=opponent.id,
            right_sha=opponent.content_sha256,
            p_left=probability,
            model=result.first.model,
        )
        store.refit(pool_id)

    store.refit(pool_id)
    store.save_plan(resume_id, pool_id, [])
    return True


def _dump_result(result: CompareResult) -> str:
    def order(item: OrderResult) -> dict:
        return {
            "left_sha256": item.left_sha256,
            "right_sha256": item.right_sha256,
            "choice": item.choice,
            "noul": item.noul,
            "model": item.model,
            "categories": item.categories,
        }

    return json.dumps({"first": order(result.first), "second": order(result.second)})


def _load_result(payload: str) -> CompareResult:
    raw = json.loads(payload)

    def order(item: dict) -> OrderResult:
        return OrderResult(
            left_sha256=item["left_sha256"],
            right_sha256=item["right_sha256"],
            choice=item["choice"],
            noul=item["noul"],
            model=item["model"],
            categories=item.get("categories") or {},
        )

    return CompareResult(first=order(raw["first"]), second=order(raw["second"]))
