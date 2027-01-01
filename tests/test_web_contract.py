"""The site copies a few constants by hand. Reading the TypeScript literals
catches an edit that updates only one side.

The reader accepts the shapes those files use today: integer exports, a list of
double-quoted strings, one-line template literals, and object arrays of
double-quoted fields. A different shape fails the test instead of being skipped.
"""

from __future__ import annotations

import re
from pathlib import Path

from resume_ab.api import MAX_UPLOAD_MB, _TOO_BIG
from resume_ab.categories import PROMPTS
from resume_ab.cohort import FIELD_IDS, FIELD_LABELS
from resume_ab.rating import ELO_CENTER, ELO_SCALE

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "lib"


def _source(name: str) -> str:
    return (WEB / name).read_text(encoding="utf-8")


def _export_number(source: str, name: str) -> int:
    match = re.search(rf"^export const {name} = (\d+);$", source, re.MULTILINE)
    if match is None:
        raise AssertionError(f"{name} is not `export const {name} = <integer>;`")
    return int(match.group(1))


def _string_list(source: str, name: str) -> tuple[str, ...]:
    match = re.search(rf"export const {name} = \[(.*?)\] as const;", source, re.DOTALL)
    if match is None:
        raise AssertionError(f"{name} is not a string array ending in `as const`")
    body = match.group(1)
    values = tuple(re.findall(r'"([^"\\]*)"', body))
    leftover = re.sub(r'"[^"\\]*"|[, \n]', "", body)
    if not values or leftover:
        raise AssertionError(
            f"{name} has an entry this check does not read: {leftover!r}"
        )
    return values


def _array_objects(source: str, name: str) -> list[str]:
    match = re.search(
        rf"export const {name}\b.*?= \[(.*?)\] as const;",
        source,
        re.DOTALL,
    )
    if match is None:
        raise AssertionError(f"{name} is not an object array ending in `as const`")
    body = match.group(1)
    objects: list[str] = []
    depth = 0
    start: int | None = None
    for index, char in enumerate(body):
        if char == "{":
            if depth == 0:
                start = index
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0 and start is not None:
                objects.append(body[start : index + 1])
                start = None
            if depth < 0:
                break
    if depth != 0 or not objects:
        raise AssertionError(f"{name} has no balanced objects")
    return objects


def _quoted(obj: str, prop: str) -> str:
    match = re.search(rf"\b{prop}:\s*\"([^\"\\]*)\"", obj)
    if match is None:
        raise AssertionError(f"{prop} is not a single double-quoted string")
    return match.group(1)


def _template(source: str, name: str) -> str:
    match = re.search(rf"^export const {name} = `([^`]*)`;$", source, re.MULTILINE)
    if match is None:
        raise AssertionError(f"{name} is not a one-line template literal")
    return match.group(1)


def test_upload_cap_matches_the_api():
    source = _source("brand.ts")
    cap = _export_number(source, "MAX_UPLOAD_MB")
    rendered = _template(source, "TOO_BIG_MESSAGE").replace(
        "${MAX_UPLOAD_MB}", str(cap)
    )
    assert "${" not in rendered
    assert cap == MAX_UPLOAD_MB
    assert rendered == _TOO_BIG
    assert "export const MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1_000_000;" in source
    api = (ROOT / "resume_ab" / "api.py").read_text(encoding="utf-8")
    assert "_MAX_BYTES = MAX_UPLOAD_MB * 1_000_000" in api


def test_elo_scale_matches_the_api():
    source = _source("elo.ts")
    assert _export_number(source, "ELO_CENTER") == ELO_CENTER
    assert _export_number(source, "ELO_SCALE") == ELO_SCALE


def test_majors_match_the_api():
    source = _source("fields.ts")
    ids = _string_list(source, "FIELD_IDS")
    objects = _array_objects(source, "FIELDS")
    assert ids == FIELD_IDS
    assert tuple(_quoted(obj, "id") for obj in objects) == FIELD_IDS
    assert tuple(_quoted(obj, "label") for obj in objects) == tuple(
        FIELD_LABELS[field_id] for field_id in FIELD_IDS
    )


def test_judge_prompts_match_the_api():
    objects = _array_objects(_source("categories.ts"), "CATEGORIES")
    site = tuple((_quoted(obj, "id"), _quoted(obj, "judgePrompt")) for obj in objects)
    assert site == PROMPTS


def test_example_elos_match_the_site():
    import json

    from resume_ab.example_sources import EXAMPLE_SOURCES
    from resume_ab.examples import EXAMPLE_ELOS

    payload = json.loads((WEB / "example-scores.json").read_text(encoding="utf-8"))
    scores = payload["scores"]
    assert tuple(scores) == tuple(source.id for source in EXAMPLE_SOURCES)
    assert EXAMPLE_ELOS == tuple(int(row["overall"]) for row in scores.values())
    cache = (WEB / "example-scores.ts").read_text(encoding="utf-8")
    for example_id, row in scores.items():
        assert (
            f'"{example_id}": {{ overall: {int(row["overall"])}, major: {int(row["major"])} }},'
            in cache
        )
    source = _source("sampleFriends.ts")
    assert "EXAMPLE_SCORES" in source
    assert 'from "./example-scores.ts"' in source


def test_college_ranking_is_a_numeric_scale():
    source = _source("colleges.ts")
    assert _export_number(source, "COLLEGE_MIN") == 1
    assert _export_number(source, "COLLEGE_MAX") == 100
    assert _export_number(source, "COLLEGE_OTHER") == 12
    for alias in _array_objects(source, "COLLEGE_ALIASES"):
        src = _quoted(alias, "from")
        dst = _quoted(alias, "to")
        assert re.fullmatch(r"[a-z0-9]+(?: [a-z0-9]+)*", src), src
        assert re.fullmatch(r"[a-z0-9]+(?: [a-z0-9]+)*", dst), dst


def test_job_prestige_is_a_numeric_scale():
    source = _source("employers.ts")
    assert _export_number(source, "PRESTIGE_MIN") == 1
    assert _export_number(source, "PRESTIGE_MAX") == 100
    assert "EMPLOYER_BANDS" not in source
    cache = (WEB / "job-prestige.ts").read_text(encoding="utf-8")
    rubric = re.search(r'export const JOB_PRESTIGE_RUBRIC = "([^"]+)";', cache)
    assert rubric is not None
    assert rubric.group(1) in {"hundred", "ten"}
    for key, score in re.findall(r'"([^"]+)": (\d+),', cache):
        company, major = key.split("|")
        assert re.fullmatch(r"[a-z0-9]+(?: [a-z0-9]+)*", company), key
        assert major in FIELD_IDS, key
        assert 1 <= int(score) <= 100, key
    froms: set[str] = set()
    for alias in _array_objects(source, "EMPLOYER_ALIASES"):
        src = _quoted(alias, "from")
        dst = _quoted(alias, "to")
        assert re.fullmatch(r"[a-z0-9]+(?: [a-z0-9]+)*", src), src
        assert re.fullmatch(r"[a-z0-9]+(?: [a-z0-9]+)*", dst), dst
        assert src not in froms, src
        froms.add(src)
