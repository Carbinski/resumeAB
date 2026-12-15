"""Job-prestige scores from Jev, cached by normalized company and major.

The chart reads the cache. It does not call Jev on a page view.
"""

from __future__ import annotations

import json
import os
import re
import threading
import time
import unicodedata
from pathlib import Path

from resume_ab.cohort import FIELD_IDS, FIELD_LABELS

PRESTIGE_MIN = 1
PRESTIGE_MAX = 100

# Index 0 through 99 is the 1-100 scale. The Score API accepts at most 10 levels,
# so a rejected or collapsed 100-level rubric falls back to these labels.
HUNDRED_CRITERIA = [str(value) for value in range(1, 101)]
TEN_LABELS = (1, 12, 23, 34, 45, 56, 67, 78, 89, 100)
TEN_CRITERIA = [str(value) for value in TEN_LABELS]

RUBRIC_HUNDRED = "hundred"
RUBRIC_TEN = "ten"

INSTRUCTIONS = (
    "Score the prestige of an early-career job at `company` in `major`, from 1 to 100. "
    "Judge the job in that field, not how famous the consumer brand is. "
    "A famous brand is not automatically high. "
    "Use the whole scale. The same kind of job should land in the same band. "
    "These examples illustrate the scale. They are not a table to look up. "
    "About 5 to 15: a local shop, a campus club, or an unknown name such as Fieldnote, "
    "in any major. "
    "About 25 to 35: McDonald's or Walmart for software. Coca-Cola for software. "
    "About 45 to 55: Infosys for software. Coca-Cola for chemical engineering. "
    "Boeing for software. "
    "About 70 to 80: Boeing or Lockheed for aerospace. Intel for computer or "
    "electrical engineering. ExxonMobil or Dow for chemical engineering. "
    "About 85 to 95: Google, NVIDIA, or Jane Street for software. NASA or SpaceX "
    "for aerospace. "
    "A famous consumer brand can sit lower when the early-career job in that major "
    "is not a strong one for the field."
)

CACHE_PATH = Path(__file__).resolve().parents[1] / "web" / "lib" / "job-prestige.json"
CACHE_TS_PATH = Path(__file__).resolve().parents[1] / "web" / "lib" / "job-prestige.ts"

_LEGAL_SUFFIXES = {
    "ag",
    "bv",
    "co",
    "company",
    "corp",
    "corporation",
    "gmbh",
    "inc",
    "incorporated",
    "limited",
    "llc",
    "llp",
    "lp",
    "ltd",
    "nv",
    "pc",
    "pbc",
    "plc",
    "pllc",
    "private",
    "pvt",
    "sa",
}

_ALIASES = {
    "alphabet": "google",
    "amazon com": "amazon",
    "amazon web services": "amazon",
    "argonne": "argonne national laboratory",
    "at t": "at and t",
    "att": "at and t",
    "aws": "amazon",
    "bae": "bae systems",
    "best buy canada": "best buy",
    "bmo": "bank of montreal",
    "bofa": "bank of america",
    "cognizant technology solutions": "cognizant",
    "cognizant technology solutions india": "cognizant",
    "boston consulting group": "bcg",
    "coke": "coca cola",
    "collins aerospace": "rtx",
    "deep mind": "deepmind",
    "deloitte touche": "deloitte",
    "delta": "delta air lines",
    "ernst and young": "ey",
    "exxon mobil": "exxonmobil",
    "facebook": "meta",
    "ge": "general electric",
    "gm": "general motors",
    "goldman": "goldman sachs",
    "goldman sachs group": "goldman sachs",
    "hcl technologies": "hcl",
    "google deepmind": "deepmind",
    "hp": "hewlett packard",
    "hpe": "hewlett packard enterprise",
    "infosys springboard": "infosys",
    "instagram": "meta",
    "j and j": "johnson and johnson",
    "johnson johnson": "johnson and johnson",
    "j p morgan": "jpmorgan",
    "j p morgan chase": "jpmorgan",
    "jhu apl": "johns hopkins applied physics laboratory",
    "johns hopkins apl": "johns hopkins applied physics laboratory",
    "jp morgan": "jpmorgan",
    "jp morgan chase": "jpmorgan",
    "jpl": "jet propulsion laboratory",
    "jpmorgan chase": "jpmorgan",
    "l3 harris": "l3harris",
    "lanl": "los alamos",
    "lincoln lab": "lincoln laboratory",
    "livermore": "lawrence livermore",
    "llnl": "lawrence livermore",
    "lockheed": "lockheed martin",
    "meta platforms": "meta",
    "mit lincoln laboratory": "lincoln laboratory",
    "nasa jpl": "jet propulsion laboratory",
    "northrop": "northrop grumman",
    "oak ridge": "oak ridge national laboratory",
    "open ai": "openai",
    "p and g": "procter and gamble",
    "ornl": "oak ridge national laboratory",
    "pratt and whitney": "rtx",
    "pricewaterhouse coopers": "pwc",
    "pricewaterhousecoopers": "pwc",
    "raytheon": "rtx",
    "raytheon technologies": "rtx",
    "sandia": "sandia national laboratories",
    "space x": "spacex",
    "square": "block",
    "swri": "southwest research institute",
    "tata consultancy services": "tcs",
    "tesla motors": "tesla",
    "texas instruments india": "texas instruments",
    "thermo fisher scientific": "thermo fisher",
    "ti": "texas instruments",
    "united health": "unitedhealth",
    "unitedhealth group": "unitedhealth",
    "whatsapp": "meta",
}

_lock = threading.Lock()
_rubric = RUBRIC_TEN
_FAILURE_TTL = 600.0
_failures: dict[str, float] = {}


def apply_judge_key() -> None:
    """Prefer JEV_KEY when it is set. Never logs either value."""
    jev = os.environ.get("JEV_KEY", "").strip()
    if jev:
        os.environ["TYPESAFE_API_KEY"] = jev


def judge_key_names() -> tuple[bool, bool]:
    """Whether JEV_KEY and TYPESAFE_API_KEY are set. Does not return the values."""
    return (
        bool(os.environ.get("JEV_KEY", "").strip()),
        bool(os.environ.get("TYPESAFE_API_KEY", "").strip()),
    )


def normalize_employer(value: str) -> str:
    """Lowercase, drop punctuation and a trailing legal suffix."""
    stripped = value.strip()
    # Fold accents so "Nestlé" and the chart key stay the same ASCII form.
    stripped = "".join(
        char
        for char in unicodedata.normalize("NFKD", stripped)
        if not unicodedata.combining(char)
    )
    # RxBB.io and PerfectMatch.ai are names, not "rxbb io". A spaced "Intune AI" stays.
    stripped = re.sub(r"(?i)(?<=\w)\.(?:io|ai|com|app|dev)\b", "", stripped)
    # C-DOT is one token. Mercedes-Benz stays two words.
    stripped = re.sub(r"(?i)\b([a-z])-([a-z]{2,})\b", r"\1\2", stripped)
    lowered = stripped.lower().replace("&", " and ")
    for mark in ("'", "’", "`"):
        lowered = lowered.replace(mark, "")
    # OCR often reads Indian "Pvt Ltd" as "Put Ltd".
    lowered = re.sub(r"\bput(?=\s+(?:ltd|limited)\b)", "pvt", lowered)
    cleaned = []
    for char in lowered:
        cleaned.append(char if ("a" <= char <= "z" or "0" <= char <= "9") else " ")
    words = "".join(cleaned).split()
    while words and words[0] == "the":
        words.pop(0)
    # "Tata Consultancy Services TCS" repeats the name as initials.
    if len(words) >= 3:
        initials = "".join(word[0] for word in words[:-1])
        if words[-1] == initials and 2 <= len(words[-1]) <= 6:
            words.pop()
    _strip_legal_tail(words)
    return " ".join(words)


def _strip_legal_tail(words: list[str]) -> None:
    while words:
        if len(words) > 2 and words[-2] == "and" and words[-1] in {"co", "company"}:
            words.pop()
            words.pop()
            continue
        if len(words) > 1:
            start = len(words)
            while start > 1 and len(words[start - 1]) == 1 and len(words) - start < 6:
                start -= 1
            glued = "".join(words[start:])
            if len(glued) > 1 and glued in _LEGAL_SUFFIXES:
                del words[start:]
                continue
        last = words[-1] if words else ""
        if len(words) > 1 and last in _LEGAL_SUFFIXES:
            words.pop()
            continue
        if words and words[-1] == "and":
            words.pop()
        return


# A team line with no parentheses: "Amazon Alexa", "PlayStation Sony Interactive Entertainment".
_LINE_PARENTS = {
    "adobe",
    "amazon",
    "apple",
    "google",
    "ibm",
    "intel",
    "linkedin",
    "meta",
    "microsoft",
    "netflix",
    "nvidia",
    "oracle",
    "playstation",
    "salesforce",
    "uber",
}


def _parent_line(key: str) -> str:
    parts = key.split()
    if 2 <= len(parts) <= 5 and parts[0] in _LINE_PARENTS:
        return parts[0]
    return key


_ROLE_NOTES = {
    "co founder",
    "cofounder",
    "founder",
    "hybrid",
    "in office",
    "intern",
    "internship",
    "on site",
    "onsite",
    "remote",
}


def _paren_parts(value: str) -> tuple[str, list[str]]:
    notes = re.findall(r"\(([^)]*)\)", value)
    main = re.sub(r"\([^)]*\)", " ", value)
    return main, notes


def _note_kind(note: str) -> str:
    if normalize_employer(note) in _ROLE_NOTES:
        return "role"
    if re.fullmatch(r"[A-Za-z]{1,6}", note.strip()):
        return "acronym"
    return "phrase"


def canonical_employer(company: str | None) -> str:
    """Canonical chart key. Parenthetical roles and unused acronyms drop off."""
    raw = (company or "").strip()
    if not raw:
        return ""
    main, notes = _paren_parts(raw)
    phrases: list[str] = []
    for note in notes:
        kind = _note_kind(note)
        if kind == "role":
            continue
        if kind == "acronym":
            alias = _ALIASES.get(normalize_employer(note))
            if alias:
                return alias
            continue
        phrases.append(note)
    main_key = normalize_employer(main)
    if main_key in _ALIASES:
        return _ALIASES[main_key]
    # "BMO (Bank of Montreal)" keeps the spelled-out name.
    if len(phrases) == 1 and re.fullmatch(r"[A-Za-z]{2,5}", main.strip()):
        phrase = normalize_employer(phrases[0])
        if phrase:
            return _ALIASES.get(phrase, phrase)
    if main_key:
        return _parent_line(_ALIASES.get(main_key, main_key))
    key = normalize_employer(raw)
    return _parent_line(_ALIASES.get(key, key))


def cache_key(company: str | None, major: str) -> str | None:
    name = canonical_employer(company)
    if not name or major not in FIELD_IDS:
        return None
    return f"{name}|{major}"


def clamp_prestige(value: int) -> int:
    return min(PRESTIGE_MAX, max(PRESTIGE_MIN, value))


def map_hundred(score: float) -> int:
    """Index 0 is prestige 1, index 99 is prestige 100."""
    return clamp_prestige(round(score) + 1)


def map_ten(score: float) -> int:
    """Map a 0-9 expected score onto the labeled numbers, then onto 1-100."""
    bounded = min(9.0, max(0.0, float(score)))
    low = int(bounded)
    high = min(9, low + 1)
    frac = bounded - low
    value = TEN_LABELS[low] + (TEN_LABELS[high] - TEN_LABELS[low]) * frac
    return clamp_prestige(round(value))


def _empty_cache() -> dict:
    return {"rubric": _rubric, "scores": {}}


def load_cache(path: Path = CACHE_PATH) -> dict:
    if not path.is_file():
        return _empty_cache()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return _empty_cache()
    if not isinstance(data, dict):
        return _empty_cache()
    scores = data.get("scores", {})
    if not isinstance(scores, dict):
        scores = {}
    clean: dict[str, int] = {}
    for key, value in scores.items():
        if isinstance(value, bool) or not isinstance(value, int):
            continue
        if PRESTIGE_MIN <= value <= PRESTIGE_MAX:
            clean[str(key)] = value
    rubric = data.get("rubric", RUBRIC_TEN)
    if rubric not in {RUBRIC_HUNDRED, RUBRIC_TEN}:
        rubric = RUBRIC_TEN
    return {"rubric": rubric, "scores": clean}


def save_cache(data: dict, path: Path = CACHE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "rubric": data.get("rubric", RUBRIC_TEN),
        "scores": dict(sorted(data.get("scores", {}).items())),
    }
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    if path == CACHE_PATH:
        _write_ts(payload)


def _write_ts(payload: dict) -> None:
    lines = [
        "/** Cached job-prestige integers, keyed by normalized company and major. */",
        f'export const JOB_PRESTIGE_RUBRIC = "{payload.get("rubric", RUBRIC_TEN)}";',
        "",
        "export const JOB_PRESTIGE: Record<string, number> = {",
    ]
    for key, score in payload.get("scores", {}).items():
        lines.append(f'  "{key}": {int(score)},')
    lines.append("};")
    lines.append("")
    CACHE_TS_PATH.write_text("\n".join(lines), encoding="utf-8")


def cached_score(
    company: str | None, major: str, path: Path = CACHE_PATH
) -> int | None:
    key = cache_key(company, major)
    if key is None:
        return None
    return load_cache(path)["scores"].get(key)


def scoring_paused(company: str | None, major: str) -> bool:
    """True when this company failed to score recently."""
    key = cache_key(company, major)
    if key is None:
        return False
    with _lock:
        failed_at = _failures.get(key)
        if failed_at is None:
            return False
        if time.monotonic() - failed_at >= _FAILURE_TTL:
            _failures.pop(key, None)
            return False
        return True


def remember_score_failure(company: str | None, major: str) -> None:
    key = cache_key(company, major)
    if key is None:
        return
    with _lock:
        _failures[key] = time.monotonic()


def clear_score_failure(company: str | None, major: str) -> None:
    key = cache_key(company, major)
    if key is None:
        return
    with _lock:
        _failures.pop(key, None)


def store_score(company: str, major: str, score: int, path: Path = CACHE_PATH) -> None:
    key = cache_key(company, major)
    if key is None:
        return
    with _lock:
        data = load_cache(path)
        data["scores"][key] = clamp_prestige(int(score))
        data["rubric"] = _rubric
        save_cache(data, path)


def _client():
    from typesafe_sdk import TypeSafeClient

    apply_judge_key()
    jev = os.environ.get("JEV_KEY", "").strip()
    if jev:
        return TypeSafeClient(api_key=jev, timeout=60)
    return TypeSafeClient(timeout=60)


def _ask(company: str, major: str, criteria: list[str]):
    from typesafe_sdk import Score

    label = FIELD_LABELS.get(major, major)
    state = {"company": company, "major": label}
    with _client() as client:
        response = client.system_one(
            state=state,
            questions={"prestige": Score(instructions=INSTRUCTIONS, criteria=criteria)},
            model="jev-latest",
        )
    return response.scores["prestige"]


def choose_rubric(company: str = "Google", major: str = "software") -> str:
    """Try the 100-level scale once. Fall back when it is rejected or collapses."""
    global _rubric
    from typesafe_sdk import TypeSafeAPIError, TypeSafeAuthenticationError

    try:
        answer = _ask(company, major, HUNDRED_CRITERIA)
    except TypeSafeAuthenticationError:
        raise
    except TypeSafeAPIError:
        _rubric = RUBRIC_TEN
        return _rubric
    levels = len(answer.probabilities)
    spread = sum(1 for value in answer.probabilities.values() if value >= 0.01)
    if levels < 100 or spread <= 1:
        _rubric = RUBRIC_TEN
        return _rubric
    _rubric = RUBRIC_HUNDRED
    return _rubric


def score_company(
    company: str,
    major: str,
    *,
    path: Path = CACHE_PATH,
    refresh: bool = False,
) -> tuple[int, float]:
    """Return the cached integer, or ask Jev once and cache it.

    The second value is confidence. A cache hit reports confidence 1.
    """
    if major not in FIELD_IDS:
        raise ValueError("unknown major")
    name = canonical_employer(company)
    if not name:
        raise ValueError("blank company")
    key = f"{name}|{major}"
    if not refresh:
        hit = load_cache(path)["scores"].get(key)
        if hit is not None:
            return hit, 1.0
    criteria = HUNDRED_CRITERIA if _rubric == RUBRIC_HUNDRED else TEN_CRITERIA
    answer = _ask(company.strip(), major, criteria)
    mapped = (
        map_hundred(answer.score)
        if _rubric == RUBRIC_HUNDRED
        else map_ten(answer.score)
    )
    store_score(name, major, mapped, path)
    clear_score_failure(name, major)
    return mapped, float(answer.confidence)


def current_rubric() -> str:
    return _rubric


def set_rubric(name: str) -> None:
    global _rubric
    if name not in {RUBRIC_HUNDRED, RUBRIC_TEN}:
        raise ValueError("unknown rubric")
    _rubric = name
