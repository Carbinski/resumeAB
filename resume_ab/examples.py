"""Example scores from the public résumé corpus.

These fill the around-you histogram so a small ladder still has a shape.
They are the overall ladder scores from placing those example résumés.
They do not change a percentile.
"""

from __future__ import annotations

import json
from pathlib import Path

_SCORES = json.loads(
    (
        Path(__file__).resolve().parents[1] / "web" / "lib" / "example-scores.json"
    ).read_text(encoding="utf-8")
)

EXAMPLE_ELOS: tuple[int, ...] = tuple(
    int(row["overall"]) for row in _SCORES["scores"].values()
)
