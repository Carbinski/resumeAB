from resume_ab.cohort import (
    Person,
    band_label,
    histogram,
    neighbors_for,
    rounded_percentile,
)


def _person(person_id: str, elo: float, company: str | None = None) -> Person:
    return Person(id=person_id, elo=elo, level="intern", company=company)


def test_percentile_rounds_to_five_percent():
    others = [900, 950, 1000, 1010, 1020, 1100, 1200]
    # 2 of 7 are strictly below 1000 -> 0.286 -> 0.30
    assert rounded_percentile(1000, others) == 0.3
    assert rounded_percentile(1000, []) is None


def test_bands():
    assert band_label(899) == "Under 900"
    assert band_label(900) == "900–1000"
    assert band_label(1000) == "1000–1100"
    assert band_label(1249) == "1100–1250"
    assert band_label(1250) == "1250+"


def test_neighbors_are_everyone_nearby_in_the_discipline_pool():
    me = _person("me", 1050, "Northwind")
    people = [
        me,
        _person("a", 1040, "Solo Co"),
        _person("b", 1060, "Second Co"),
        _person("c", 1030, "Third Co"),
        _person("peer", 1050, "Bank"),
        _person("far", 1400, "Way Up"),
        Person(id="anchor", elo=1050, level="intern", company="Hidden", synthetic=True),
        Person(id="gone", elo=1050, level="intern", company="Deleted", tombstoned=True),
        Person(
            id="unplaced", elo=1050, level="intern", company="Waiting", placed=False
        ),
    ]
    cards = neighbors_for(me, people)

    companies = {card.company for card in cards}
    assert companies == {"Solo Co", "Second Co", "Third Co", "Bank"}
    assert all(card.relation == "same" for card in cards)


def test_histogram_skips_synthetics_and_unplaced():
    people = [
        _person("a", 950),
        Person(id="b", elo=1300, level="intern", synthetic=True),
        Person(id="c", elo=1050, level="intern", placed=False),
        Person(id="d", elo=1120, level="newgrad"),
    ]
    counts = {row["label"]: row["count"] for row in histogram(people)}
    assert counts["900–1000"] == 1
    assert counts["1100–1250"] == 1
    assert counts["1250+"] == 0
    assert sum(counts.values()) == 2
