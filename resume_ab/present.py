"""JSON shapes the website already expects, plus the public band view."""

from __future__ import annotations

from resume_ab.cohort import (
    FIELD_IDS,
    FIELD_LABELS,
    MATCH_BUDGET,
    Neighbor,
    Person,
    band_label,
    field_pool,
    histogram,
    neighbors_for,
    rounded_percentile,
)
from resume_ab.compare import CompareResult, aggregate_categories, aggregate_result
from resume_ab.rating import elo_after
from resume_ab.store import Membership, Resume, Store

_PLACED = frozenset({"provisional", "rated"})


def versions_payload(store: Store, resumes: list[Resume]) -> list[dict]:
    """Every version of one user. Each pool is read once, not once per version."""
    pools: dict[str, list[Person]] = {}
    return [version_payload(store, resume, pools) for resume in resumes]


def version_payload(store: Store, resume: Resume, pools: dict[str, list[Person]] | None = None) -> dict:
    """``pools`` caches pool members by pool id across calls in one response."""
    discipline = resume.discipline if resume.discipline in FIELD_IDS else ""
    memberships = store.memberships_for(resume.id)
    pool = field_pool(discipline) if discipline else ""
    primary = memberships.get(pool) if pool else None
    elo = primary.elo if primary else 1000.0
    placed = (primary.status if primary else "placing") in _PLACED
    if pools is None:
        pools = {}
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
        "ratings": {"overall": round(elo)},
        "fields": _fields(memberships),
        "categories": {
            category_id: round(score)
            for category_id, score in store.category_scores(resume.id).items()
        },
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


def user_payload(user) -> dict:
    return {
        "email": user.email,
        "nameOnResume": user.name_on_resume,
        "company": user.company,
        "discipline": user.discipline or "",
        "scoresPublic": bool(user.scores_public),
    }


def person_card(store: Store, viewer, other) -> dict:
    """A findable person. Email and résumé text stay off this card.

    Scores are included for the viewer, an accepted connection, or anyone who
    made their scores public. A private stranger is still a card, so they can
    be asked to connect.
    """
    state = "self" if viewer.id == other.id else store.connection_state(viewer.id, other.id)
    allowed = state in {"self", "connected"} or bool(other.scores_public)
    card = {
        "id": other.id,
        "name": other.name_on_resume,
        "company": other.company,
        "connection": state,
        "scoresPublic": bool(other.scores_public),
    }
    if allowed:
        card["scores"] = public_scores(store, other.id)
    return card


def public_scores(store: Store, user_id: str) -> list[dict]:
    """Discipline Elos for the latest published résumé. Quality scores are omitted."""
    resume = store.latest_published(user_id)
    memberships = store.memberships_for(resume.id) if resume is not None else {}
    scores = []
    for field_id in FIELD_IDS:
        membership = memberships.get(field_pool(field_id))
        if membership is None:
            status = "not_rated"
            elo = None
        elif membership.status in _PLACED:
            status = membership.status
            elo = round(membership.elo)
        else:
            status = "unavailable"
            elo = None
        scores.append(
            {
                "id": field_id,
                "label": FIELD_LABELS[field_id],
                "elo": elo,
                "status": status,
            }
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


def _fields(memberships) -> dict[str, dict]:
    payload = {}
    for field_id in FIELD_IDS:
        membership = memberships.get(field_pool(field_id))
        payload[field_id] = {
            "elo": _role_elo(membership),
            "status": membership.status if membership else None,
            "message": membership.error if membership and membership.error else None,
        }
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
        if person.placed and not person.synthetic and not person.tombstoned and person.id != resume.id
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
        "status": overall.status if overall else "placing",
        "message": overall.error if overall and overall.error else None,
        "band": band_label(elo),
        "percentile": rounded_percentile(elo, others) if placed else None,
        "histogram": histogram(people),
        "neighbors": [_neighbor(card) for card in cards],
        "matchesPlayed": overall.match_count if overall else 0,
        "matchBudget": MATCH_BUDGET,
    }


def _shown_elo(version: dict, field: str):
    """A discipline that has not been placed stays missing. The headline Elo is not a substitute."""
    if field == "overall":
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
