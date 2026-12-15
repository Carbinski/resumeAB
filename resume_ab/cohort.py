"""Elo bands and who is allowed to appear around a person."""

from __future__ import annotations

from dataclasses import dataclass

from resume_ab.examples import EXAMPLE_ELOS

# (inclusive lower bound, exclusive upper bound, label). The last band is open.
# Fifty-point steps keep the around-you histogram finer than the old wide bands.
BANDS: tuple[tuple[float, float, str], ...] = (
    (float("-inf"), 850, "Under 850"),
    (850, 900, "850–900"),
    (900, 950, "900–950"),
    (950, 1000, "950–1000"),
    (1000, 1050, "1000–1050"),
    (1050, 1100, "1050–1100"),
    (1100, 1150, "1100–1150"),
    (1150, 1200, "1150–1200"),
    (1200, 1250, "1200–1250"),
    (1250, 1300, "1250–1300"),
    (1300, 1350, "1300–1350"),
    (1350, float("inf"), "1350+"),
)

MATCH_BUDGET = 8
NEIGHBOR_LIMIT = 8
# One ladder per broad discipline. Interns and new grads share it.
FIELD_IDS = (
    "software",
    "aerospace",
    "biomedical",
    "mechanical",
    "electrical",
    "civil",
    "chemical",
    "computer",
    "finance",
    "consulting",
)
FIELD_LABELS = {
    "software": "Software engineering",
    "aerospace": "Aerospace engineering",
    "biomedical": "Biomedical engineering",
    "mechanical": "Mechanical engineering",
    "electrical": "Electrical engineering",
    "civil": "Civil engineering",
    "chemical": "Chemical engineering",
    "computer": "Computer engineering",
    "finance": "Finance",
    "consulting": "Consulting",
}


# Shared ladder. The judge prompt names no major.
OVERALL_POOL = "overall"

_COMPANY_SUFFIXES = {
    "inc",
    "llc",
    "ltd",
    "corp",
    "corporation",
    "co",
    "company",
    "pvt",
    "limited",
    "plc",
}


def field_pool(field: str) -> str:
    return f"field:{field}"


def band_index(elo: float) -> int:
    for index, (lower, upper, _) in enumerate(BANDS):
        if lower <= elo < upper:
            return index
    return len(BANDS) - 1


def band_label(elo: float) -> str:
    return BANDS[band_index(elo)][2]


def rounded_percentile(elo: float, others: list[float]) -> float | None:
    """Share of ``others`` strictly below ``elo``, rounded to the nearest 5%."""
    if not others:
        return None
    raw = sum(1 for score in others if score < elo) / len(others)
    return round(raw * 20) / 20


def company_key(company: str | None) -> str:
    """Case-folded company name, with a trailing legal suffix removed."""
    if not company or not company.strip():
        return ""
    words = "".join(char.lower() if char.isalnum() else " " for char in company).split()
    while len(words) > 1 and words[-1] in _COMPANY_SUFFIXES:
        words.pop()
    return " ".join(words)


@dataclass(frozen=True)
class Person:
    id: str
    elo: float
    level: str
    company: str | None = None
    synthetic: bool = False
    tombstoned: bool = False
    placed: bool = True


@dataclass(frozen=True)
class Neighbor:
    company: str | None
    level: str
    relation: str  # same | above | below


# TODO: Have a model auto-classify the résumé into an industry so we know what
# to compare it to. Neighbors are the whole discipline until that exists.
def neighbors_for(person: Person, people: list[Person]) -> list[Neighbor]:
    """Anonymous cards in this discipline pool.

    The caller passes one discipline ladder. Company is shown whenever the
    person typed one. Repeated company names collapse to one card.
    """
    others = [
        candidate
        for candidate in people
        if candidate.id != person.id
        and not candidate.synthetic
        and not candidate.tombstoned
        and candidate.placed
    ]
    own_band = band_index(person.elo)
    nearby = [
        candidate
        for candidate in others
        if abs(band_index(candidate.elo) - own_band) <= 1
    ]
    nearby.sort(
        key=lambda candidate: (
            abs(band_index(candidate.elo) - own_band),
            abs(candidate.elo - person.elo),
        )
    )
    unique: list[Neighbor] = []
    seen: set[str] = set()
    for candidate in nearby:
        key = company_key(candidate.company)
        marker = key or "__blank__"
        if marker in seen:
            continue
        seen.add(marker)
        unique.append(
            Neighbor(
                company=candidate.company or None,
                level=candidate.level,
                relation=_relation(band_index(candidate.elo) - own_band),
            )
        )
        if len(unique) >= NEIGHBOR_LIMIT:
            break
    return unique


def _relation(band_delta: int) -> str:
    if band_delta > 0:
        return "above"
    if band_delta < 0:
        return "below"
    return "same"


def histogram(people: list[Person]) -> list[dict]:
    counts = [0] * len(BANDS)
    for person in people:
        if person.synthetic or person.tombstoned or not person.placed:
            continue
        counts[band_index(person.elo)] += 1
    for elo in EXAMPLE_ELOS:
        counts[band_index(elo)] += 1
    return [
        {"id": label.lower().replace(" ", "-"), "label": label, "count": count}
        for count, (_, _, label) in zip(counts, BANDS)
    ]
