"""Prestige mapping and cache keys. These tests do not call Jev."""

from pathlib import Path

from resume_ab.prestige import (
    cache_key,
    canonical_employer,
    load_cache,
    map_hundred,
    map_ten,
    normalize_employer,
    save_cache,
)


def test_normalize_matches_the_chart_keys():
    assert normalize_employer("McKinsey & Company") == "mckinsey"
    assert normalize_employer("Johnson & Johnson") == "johnson and johnson"
    assert normalize_employer("AT&T Inc.") == "at and t"
    assert normalize_employer("Google, L.L.C.") == "google"
    assert normalize_employer("  The Boeing Company  ") == "boeing"
    assert canonical_employer("Alphabet") == "google"
    assert canonical_employer("Coke") == "coca cola"
    assert canonical_employer("NVIDIA Corporation") == "nvidia"
    assert canonical_employer("Xopuntech India Pvt. Ltd") == "xopuntech india"
    assert canonical_employer("BMO (Bank of Montreal)") == "bank of montreal"
    assert canonical_employer("RxBB.io") == "rxbb"
    assert canonical_employer("PerfectMatch.ai") == "perfectmatch"
    assert canonical_employer("Intune AI") == "intune ai"
    assert (
        canonical_employer("Cognizant Technology Solutions India Put Ltd")
        == "cognizant"
    )
    assert canonical_employer("Amazon Web Services (AWS)") == "amazon"
    assert canonical_employer("Tata Consultancy Services TCS") == "tcs"
    assert canonical_employer("GOCO (co-founder)") == "goco"
    assert canonical_employer("Texas Instruments India") == "texas instruments"
    assert canonical_employer("Amazon Alexa") == "amazon"
    assert (
        canonical_employer("PlayStation Sony Interactive Entertainment")
        == "playstation"
    )
    assert canonical_employer("Intune AI") == "intune ai"


def test_blank_company_has_no_cache_key():
    assert cache_key("", "software") is None
    assert cache_key("   ", "software") is None
    assert cache_key(None, "software") is None
    assert cache_key("NVIDIA", "software") == "nvidia|software"


def test_hundred_level_index_maps_onto_1_to_100():
    assert map_hundred(0) == 1
    assert map_hundred(99) == 100
    assert map_hundred(48.4) == 49


def test_ten_level_score_maps_onto_1_to_100():
    assert map_ten(0) == 1
    assert map_ten(9) == 100
    mid = map_ten(4)
    assert 1 <= mid <= 100
    assert map_ten(4) < map_ten(8)


def test_accented_company_folds_to_the_ascii_chart_key():
    assert normalize_employer("Nestlé") == "nestle"
    assert canonical_employer("Société Générale") == "societe generale"
    assert cache_key("Nestlé", "software") == "nestle|software"


def test_a_corrupt_cache_reads_as_empty(tmp_path: Path):
    path = tmp_path / "job-prestige.json"
    path.write_text("{not json", encoding="utf-8")
    assert load_cache(path)["scores"] == {}


def test_cache_round_trip_keeps_scores(tmp_path: Path):
    path = tmp_path / "job-prestige.json"
    save_cache({"rubric": "ten", "scores": {"nestle|software": 40}}, path)
    assert load_cache(path)["scores"]["nestle|software"] == 40
    assert not list(tmp_path.glob(".job-prestige.json.*.tmp"))
