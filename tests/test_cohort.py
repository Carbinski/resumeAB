from resume_ab.cohort import (
    BANDS,
    Person,
    band_index,
    band_label,
    histogram,
    neighbors_for,
    rounded_percentile,
)
from resume_ab.examples import EXAMPLE_ELOS


def _person(person_id: str, elo: float, company: str | None = None) -> Person:
    return Person(id=person_id, elo=elo, level="intern", company=company)


def test_percentile_rounds_to_five_percent():
    others = [900, 950, 1000, 1010, 1020, 1100, 1200]
    # 2 of 7 are strictly below 1000 -> 0.286 -> 0.30
    assert rounded_percentile(1000, others) == 0.3
    assert rounded_percentile(1000, []) is None


def test_bands():
    assert band_label(849) == "Under 850"
    assert band_label(850) == "850–900"
    assert band_label(900) == "900–950"
    assert band_label(1000) == "1000–1050"
    assert band_label(1249) == "1200–1250"
    assert band_label(1250) == "1250–1300"
    assert band_label(1350) == "1350+"
    assert len(BANDS) == 12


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
    assert all(card.relation in {"same", "above", "below"} for card in cards)
    assert any(card.relation == "same" for card in cards)


def test_histogram_skips_synthetics_and_unplaced():
    people = [
        _person("a", 950),
        Person(id="b", elo=1300, level="intern", synthetic=True),
        Person(id="c", elo=1050, level="intern", placed=False),
        Person(id="d", elo=1120, level="newgrad"),
    ]
    counts = {row["label"]: row["count"] for row in histogram(people)}
    baseline = {row["label"]: row["count"] for row in histogram([])}
    assert counts["950–1000"] == baseline["950–1000"] + 1
    assert counts["1100–1150"] == baseline["1100–1150"] + 1
    assert counts["1300–1350"] == baseline["1300–1350"]
    assert sum(counts.values()) == sum(baseline.values()) + 2
    assert sum(baseline.values()) == len(EXAMPLE_ELOS)
    assert len(histogram([])) == len(BANDS)
    assert band_index(950) == band_index(999)


def test_company_key_keeps_a_one_word_name():
    from resume_ab.cohort import company_key

    assert company_key("Inc") == "inc"
    assert company_key("Solo Co") == "solo"
    assert company_key("Solo Co Inc") == "solo"
    assert company_key(None) == ""


def test_neighbors_show_unique_companies():
    me = _person("me", 1050, "Northwind")
    people = [
        me,
        _person("a", 1048, "Solo Co"),
        _person("b", 1049, "Solo Co"),
        _person("c", 1051, "solo co"),
        _person("d", 1052, "Solo Co Inc"),
        _person("e", 1060, "Second Co"),
        _person("f", 1030, "Third Co"),
        _person("g", 1055, None),
        _person("h", 1056, None),
    ]
    cards = neighbors_for(me, people)
    companies = [card.company for card in cards]
    folded = [
        " ".join(
            word
            for word in (company or "").lower().replace(".", "").split()
            if word not in {"inc", "llc", "ltd"}
        )
        for company in companies
    ]
    assert folded.count("solo co") == 1
    assert "Second Co" in companies
    assert "Third Co" in companies
    assert companies.count(None) == 1
