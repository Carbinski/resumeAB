"""JSON shapes the website already expects, plus the public band view."""

from __future__ import annotations

from resume_ab.cohort import (
    FIELD_IDS,
    FIELD_LABELS,
    MATCH_BUDGET,
    OVERALL_POOL,
    Neighbor,
    Person,
    band_label,
    field_pool,
    histogram,
    neighbors_for,
    rounded_percentile,
)
from resume_ab.compare import CompareResult, aggregate_categories, aggregate_result
from resume_ab.extract import extract_resume
from resume_ab.rating import category_center, elo_after, shown_category_scores
from resume_ab.store import Membership, Resume, Store, User

_PLACED = frozenset({"provisional", "rated"})


def versions_payload(store: Store, resumes: list[Resume]) -> list[dict]:
    """Every version of one user. Each pool is read once, not once per version."""
    pools: dict[str, list[Person]] = {}
    return [version_payload(store, resume, pools) for resume in resumes]


def version_payload(
    store: Store, resume: Resume, pools: dict[str, list[Person]] | None = None
) -> dict:
    """``pools`` caches pool members by pool id across calls in one response."""
    discipline = resume.discipline if resume.discipline in FIELD_IDS else ""
    memberships = store.memberships_for(resume.id)
    overall = memberships.get(OVERALL_POOL)
    overall_elo = overall.elo if overall else 1000.0
    overall_placed = (overall.status if overall else "placing") in _PLACED
    pool = field_pool(discipline) if discipline else ""
    primary = memberships.get(pool) if pool else None
    elo = primary.elo if primary else 1000.0
    placed = (primary.status if primary else "placing") in _PLACED
    if pools is None:
        pools = {}
    if OVERALL_POOL not in pools:
        pools[OVERALL_POOL] = _people(store, OVERALL_POOL)
    if pool and pool not in pools:
        pools[pool] = _people(store, pool)
    return {
        "id": resume.id,
        "discipline": discipline,
        "company": resume.company,
        "label": resume.label or "Draft",
        "fileName": resume.file_name or "resume",
        "uploadedAt": resume.created_at,
        "note": resume.note,
        "ratings": {"overall": round(overall_elo)},
        "fields": _fields(store, resume, memberships, pools),
        "categories": _shown_categories(
            store, resume, overall, overall_placed, primary
        ),
        "overallStanding": _standing(
            resume,
            overall,
            pools.get(OVERALL_POOL, []),
            elo=overall_elo,
            placed=overall_placed,
        ),
        "standing": _standing(
            resume,
            primary,
            pools.get(pool, []) if pool else [],
            elo=elo,
            placed=placed,
        ),
    }


def comparison_payload(
    store: Store,
    left: Resume,
    right: Resume,
    result: CompareResult,
    *,
    role: str,
) -> dict:
    """``left`` is résumé A and ``right`` is résumé B, matching the website."""
    a, b = versions_payload(store, [left, right])
    left_overall = a["ratings"]["overall"]
    return {
        "a": a,
        "b": b,
        "role": role,
        "pB": 1 - aggregate_result(result),
        "eloA": _shown_elo(a, role),
        "eloB": _shown_elo(b, role),
        "orders": [
            _order_payload("a", result.first),
            _order_payload("b", result.second),
        ],
        "categories": [
            _category_duel(category_id, p_left, left_overall)
            for category_id, p_left in aggregate_categories(result).items()
        ],
    }


def shown_school(store: Store, user: User) -> str | None:
    """The school on the profile, or the one read from the latest published résumé."""
    if user.school:
        return user.school
    resume = store.latest_published(user.id)
    text = resume.redacted_text if resume else None
    if not text:
        return None
    return extract_resume(text).school


def user_payload(store: Store, user: User) -> dict:
    return {
        "email": user.email,
        "nameOnResume": user.name_on_resume,
        "company": user.company,
        "school": shown_school(store, user),
        "discipline": user.discipline or "",
        "scoresPublic": bool(user.scores_public),
    }


def person_card(store: Store, viewer, other) -> dict:
    """A findable person. Email and résumé text stay off this card.

    Scores are included for the viewer, an accepted connection, or anyone who
    made their scores public. A private stranger is still a card, so they can
    be asked to connect.
    """
    state = (
        "self" if viewer.id == other.id else store.connection_state(viewer.id, other.id)
    )
    allowed = state in {"self", "connected"} or bool(other.scores_public)
    card = {
        "id": other.id,
        "name": other.name_on_resume,
        "company": other.company,
        "school": shown_school(store, other),
        "discipline": other.discipline or "",
        "connection": state,
        "scoresPublic": bool(other.scores_public),
    }
    if allowed:
        card["scores"] = public_scores(store, other.id)
    return card


def _public_score(score_id: str, label: str, membership: Membership | None) -> dict:
    if membership is None:
        status = "not_rated"
        elo = None
    elif membership.status in _PLACED:
        status = membership.status
        elo = round(membership.elo)
    else:
        status = "unavailable"
        elo = None
    return {"id": score_id, "label": label, "elo": elo, "status": status}


def public_scores(store: Store, user_id: str) -> list[dict]:
    """Overall and major Elos for the latest published résumé. Quality scores are omitted."""
    resume = store.latest_published(user_id)
    memberships = store.memberships_for(resume.id) if resume is not None else {}
    scores = [_public_score(OVERALL_POOL, "Overall", memberships.get(OVERALL_POOL))]
    for field_id in FIELD_IDS:
        scores.append(
            _public_score(
                field_id, FIELD_LABELS[field_id], memberships.get(field_pool(field_id))
            )
        )
    return scores


def _people(store: Store, pool_id: str) -> list[Person]:
    return [_person(row) for row in store.pool_rows(pool_id)]


def _person(row) -> Person:
    return Person(
        id=row["id"],
        elo=row["elo"],
        level=row["level"] or "",
        company=row["company"],
        synthetic=bool(row["is_synthetic"]),
        tombstoned=bool(row["tombstoned"]),
        placed=row["status"] in _PLACED,
    )


def _fields(
    store: Store,
    resume: Resume,
    memberships,
    pools: dict[str, list[Person]],
) -> dict[str, dict]:
    payload = {}
    for field_id in FIELD_IDS:
        pool_id = field_pool(field_id)
        membership = memberships.get(pool_id)
        entry = {
            "elo": _role_elo(membership),
            "status": membership.status if membership else None,
            "message": membership.error if membership and membership.error else None,
        }
        if membership is not None:
            if pool_id not in pools:
                pools[pool_id] = _people(store, pool_id)
            elo = membership.elo
            placed = membership.status in _PLACED
            entry["standing"] = _standing(
                resume,
                membership,
                pools.get(pool_id, []),
                elo=elo,
                placed=placed,
            )
        payload[field_id] = entry
    return payload


def _role_elo(membership: Membership | None) -> int | None:
    if membership is None or membership.status not in _PLACED:
        return None
    return round(membership.elo)


def _standing(
    resume: Resume,
    overall: Membership | None,
    people: list[Person],
    *,
    elo: float,
    placed: bool,
) -> dict:
    others = [
        person.elo
        for person in people
        if person.placed
        and not person.synthetic
        and not person.tombstoned
        and person.id != resume.id
    ]
    me = Person(
        id=resume.id,
        elo=elo,
        level=resume.level or "",
        company=resume.company,
        placed=placed,
    )
    cards = neighbors_for(me, people) if placed else []
    return {
        "status": overall.status if overall else "unrated",
        "message": overall.error if overall and overall.error else None,
        "band": band_label(elo),
        "percentile": rounded_percentile(elo, others) if placed else None,
        "histogram": histogram(people),
        "neighbors": [_neighbor(card) for card in cards],
        "matchesPlayed": overall.match_count if overall else 0,
        "matchBudget": MATCH_BUDGET,
    }


def _shown_categories(
    store: Store,
    resume: Resume,
    overall: Membership | None,
    overall_placed: bool,
    field: Membership | None,
) -> dict[str, int]:
    """Quality Elos centered on the headline the page is showing."""
    raw = store.category_scores(resume.id)
    if not raw:
        return {}
    center = category_center(
        overall.elo if overall is not None else None,
        overall_placed,
        field.elo if field is not None else None,
    )
    return {
        category_id: round(score)
        for category_id, score in shown_category_scores(center, raw).items()
    }


def _shown_elo(version: dict, field: str):
    """A ladder that has not been placed stays missing. The other ladder is not a substitute."""
    if field == "overall":
        standing = version.get("overallStanding") or {}
        if standing.get("status") not in _PLACED:
            return None
        return version["ratings"]["overall"]
    entry = version["fields"].get(field) or {}
    return entry.get("elo")


def _category_duel(category_id: str, p_left: float, left_overall: float) -> dict:
    p_b = 1 - p_left
    return {
        "id": category_id,
        "pB": p_b,
        "eloA": left_overall,
        "eloB": round(elo_after(left_overall, p_b)),
    }


def _neighbor(card: Neighbor) -> dict:
    return {
        "company": card.company,
        "relation": card.relation,
    }


def _order_payload(left: str, order) -> dict:
    probabilities = order.choice.get("probabilities") or {}
    left_p = float(probabilities.get("left", order.noul))
    right_p = float(probabilities.get("right", 1 - left_p))
    choice = order.choice.get("choice")
    if choice not in {"left", "right"}:
        choice = "left" if left_p >= right_p else "right"
    confidence = order.choice.get("confidence")
    if confidence is None:
        confidence = abs(left_p - right_p)
    return {
        "left": left,
        "choice": choice,
        "probabilities": {"left": left_p, "right": right_p},
        "confidence": confidence,
        "noul": order.noul,
        "model": order.model,
    }
