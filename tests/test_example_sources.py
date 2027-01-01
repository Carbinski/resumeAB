"""Each example chart row is one public résumé, and the company is on it."""

from __future__ import annotations

import re
from pathlib import Path

from resume_ab.cohort import FIELD_IDS
from resume_ab.example_sources import EXAMPLE_SOURCES
from resume_ab.prestige import canonical_employer

ROOT = Path(__file__).resolve().parents[1]


def _company_on_resume(company: str, text: str) -> bool:
    blob = text.lower().replace("’", "'")
    needle = company.lower().replace("’", "'")
    if needle in blob:
        return True
    if canonical_employer(company) and canonical_employer(company) in blob:
        return True
    tokens = [
        token for token in re.sub(r"[^a-z0-9]+", " ", needle).split() if len(token) >= 4
    ]
    return bool(tokens) and all(token in blob for token in tokens)


def test_example_sources_are_distinct_corpus_resumes():
    assert len(EXAMPLE_SOURCES) >= 40
    ids = [source.id for source in EXAMPLE_SOURCES]
    files = [(source.corpus, source.file) for source in EXAMPLE_SOURCES]
    assert len(ids) == len(set(ids))
    assert len(files) == len(set(files))
    for source in EXAMPLE_SOURCES:
        assert source.discipline in FIELD_IDS
        path = ROOT / "tests" / "fixtures" / source.corpus / source.file
        assert path.is_file(), source.id
        text = path.read_text(encoding="utf-8")
        if source.company:
            assert _company_on_resume(source.company, text), source.id
