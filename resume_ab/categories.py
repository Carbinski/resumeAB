"""The six quality questions. Wording matches ``web/lib/categories.ts``."""

from __future__ import annotations

# (id, prompt). Role fit has a second wording when no job description is in the state.
PROMPTS: tuple[tuple[str, str], ...] = (
    (
        "impact",
        "Which resume shows more concrete, measurable impact from the candidate's work?",
    ),
    ("depth", "Which resume shows deeper technical skill on harder problems?"),
    (
        "leadership",
        "Which resume shows stronger leadership and ownership of outcomes?",
    ),
    ("fit", "Which resume is a closer match to the role in `role_description`?"),
    (
        "trajectory",
        "Which resume shows stronger growth and more recent, relevant work?",
    ),
    ("clarity", "Which resume communicates its strengths more clearly?"),
)

FIT_WITHOUT_ROLE = "Which resume reads as a closer match to a strong early-career role?"

FIELD_DESCRIPTIONS = {
    "software": "Software engineer. Building and shipping software.",
    "aerospace": (
        "Aerospace engineer. Structures, flight systems, guidance, and vehicles."
    ),
    "biomedical": (
        "Biomedical engineer. Devices, clinical or lab data, and healthcare technology."
    ),
    "mechanical": "Mechanical engineer. Mechanisms, CAD, manufacturing, and hardware.",
    "electrical": "Electrical engineer. Circuits, embedded systems, power, and electronics.",
    "civil": "Civil engineer. Infrastructure, structures, transportation, and construction.",
    "chemical": "Chemical engineer. Process design, reactions, and production systems.",
    "computer": "Computer engineer. Hardware, embedded systems, and architecture.",
    "finance": "Finance. Markets, accounting, banking, and analysis.",
    "consulting": "Consulting. Client work, strategy, and structured problem solving.",
}
