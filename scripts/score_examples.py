"""Place the example résumés and score their companies.

Writes ladder Elo to web/lib/example-scores.json and company prestige to the
chart cache. Does not print API keys or résumé text.

The placement database stays in data/example-scores, which is gitignored.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from resume_ab.cohort import OVERALL_POOL, field_pool  # noqa: E402
from resume_ab.example_sources import EXAMPLE_SOURCES, ExampleSource  # noqa: E402
from resume_ab.judge import JevJudge  # noqa: E402
from resume_ab.place import place_resume  # noqa: E402
from resume_ab.prestige import (  # noqa: E402
    apply_judge_key,
    choose_rubric,
    current_rubric,
    judge_key_names,
    score_company,
)
from resume_ab.redact import redact  # noqa: E402
from resume_ab.store import Store  # noqa: E402
from typesafe_sdk import TypeSafeAuthenticationError  # noqa: E402

SCORES_PATH = ROOT / "web" / "lib" / "example-scores.json"
SCORES_TS_PATH = ROOT / "web" / "lib" / "example-scores.ts"
DATA_DIR = ROOT / "data" / "example-scores"


def fixture_path(source: ExampleSource) -> Path:
    return ROOT / "tests" / "fixtures" / source.corpus / source.file


def score_prestige(*, refresh: bool) -> None:
    rubric = choose_rubric()
    print(f"rubric: {rubric}", flush=True)
    seen: set[tuple[str, str]] = set()
    for source in EXAMPLE_SOURCES:
        if not source.company:
            continue
        pair = (source.company, source.discipline)
        if pair in seen:
            continue
        seen.add(pair)
        score, confidence = score_company(
            source.company, source.discipline, refresh=refresh
        )
        print(
            f"{source.company}\t{source.discipline}\t{score}\t{confidence:.3f}",
            flush=True,
        )
    print(f"rubric_used: {current_rubric()}", flush=True)


def _open_store() -> Store:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    store = Store(DATA_DIR / "ladder.db", DATA_DIR / "blobs")
    store.seed_anchors()
    return store


def _resume_id(store: Store, source: ExampleSource) -> str:
    """Return the published résumé for this example, creating it once."""
    marker = DATA_DIR / "ids.json"
    ids = json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() else {}
    existing = ids.get(source.id)
    if existing and store.get_resume(existing) is not None:
        return existing
    text = redact(fixture_path(source).read_text(encoding="utf-8"))
    user = store.create_user(
        email=f"{source.id}@example.invalid",
        password="example-score-pass",
        name_on_resume="Example",
        level=source.level,
        industry="",
        company=source.company,
        discipline=source.discipline,
    )
    resume, _stored = store.add_resume(
        user=user,
        file_name=source.file,
        source_type="txt",
        redacted_text=text,
        note="",
        published=True,
        label=source.id,
    )
    ids[source.id] = resume.id
    marker.write_text(json.dumps(ids, indent=2) + "\n", encoding="utf-8")
    return resume.id


def place_examples() -> dict[str, dict[str, int]]:
    store = _open_store()
    judge = JevJudge()
    resume_ids: dict[str, str] = {}
    for source in EXAMPLE_SOURCES:
        resume_id = _resume_id(store, source)
        resume_ids[source.id] = resume_id
        print(f"placing {source.id} {source.corpus}/{source.file}", flush=True)
        place_resume(store, judge, resume_id, OVERALL_POOL)
        place_resume(store, judge, resume_id, field_pool(source.discipline))
        memberships = store.memberships_for(resume_id)
        overall = memberships.get(OVERALL_POOL)
        field = memberships.get(field_pool(source.discipline))
        if overall is None or overall.status != "rated":
            raise RuntimeError(f"{source.id} overall ladder is not rated")
        if field is None or field.status != "rated":
            raise RuntimeError(f"{source.id} major ladder is not rated")

    # Later matches refit the pool, so read every Elo after the last placement.
    scores: dict[str, dict[str, int]] = {}
    for source in EXAMPLE_SOURCES:
        memberships = store.memberships_for(resume_ids[source.id])
        overall = memberships[OVERALL_POOL]
        field = memberships[field_pool(source.discipline)]
        scores[source.id] = {
            "overall": round(overall.elo),
            "major": round(field.elo),
        }
        print(
            f"{source.id}\t{scores[source.id]['overall']}\t{scores[source.id]['major']}",
            flush=True,
        )
    return scores


def write_scores(scores: dict[str, dict[str, int]]) -> None:
    ordered = {source.id: scores[source.id] for source in EXAMPLE_SOURCES}
    SCORES_PATH.write_text(
        json.dumps({"scores": ordered}, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "/** Ladder Elo for each example résumé. Overall fills the histogram. Major is the chart. */",
        "export const EXAMPLE_SCORES: Record<string, { overall: number; major: number }> = {",
    ]
    for example_id, score in ordered.items():
        lines.append(
            f'  "{example_id}": {{ overall: {score["overall"]}, major: {score["major"]} }},'
        )
    lines.append("};")
    lines.append("")
    SCORES_TS_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--prestige-only", action="store_true")
    parser.add_argument("--elo-only", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()

    apply_judge_key()
    jev_set, typesafe_set = judge_key_names()
    print(f"JEV_KEY set: {jev_set}")
    print(f"TYPESAFE_API_KEY set: {typesafe_set}")
    if not jev_set and not typesafe_set:
        print("No judge key is set.")
        return 1

    try:
        if not args.elo_only:
            score_prestige(refresh=args.refresh)
        if not args.prestige_only:
            write_scores(place_examples())
    except TypeSafeAuthenticationError:
        print("The judge key was rejected.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
