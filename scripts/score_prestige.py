"""Score company prestige with Jev and write the chart cache.

Prints company, major, score, and confidence. Does not print API keys.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from resume_ab.cohort import FIELD_IDS  # noqa: E402
from resume_ab.prestige import (  # noqa: E402
    apply_judge_key,
    choose_rubric,
    current_rubric,
    judge_key_names,
    score_company,
)

SANITY_COMPANIES = (
    "Coca-Cola",
    "McDonald's",
    "Walmart",
    "Google",
    "NVIDIA",
    "OpenAI",
    "Jane Street",
    "NASA",
    "Boeing",
    "SpaceX",
    "ExxonMobil",
    "Dow",
    "Medtronic",
    "Bechtel",
    "Intel",
    "Infosys",
    "Fieldnote",
    "Stripe",
)
SANITY_MAJORS = ("software", "chemical", "aerospace", "civil")

LONG_COMPANIES = SANITY_COMPANIES + (
    "Anthropic",
    "ASML",
    "Citadel",
    "DeepMind",
    "TSMC",
    "Two Sigma",
    "Apple",
    "Microsoft",
    "Meta",
    "Amazon",
    "Lockheed Martin",
    "Northrop Grumman",
    "Palantir",
    "Tesla",
    "McKinsey",
    "Goldman Sachs",
    "JPMorgan",
    "Airbus",
    "GE Aerospace",
    "Qualcomm",
    "AMD",
    "IBM",
    "Oracle",
    "Salesforce",
    "Texas Instruments",
    "Johnson & Johnson",
    "Pfizer",
    "Merck",
    "Abbott",
    "Thermo Fisher",
    "Bechtel",
    "AECOM",
    "Caterpillar",
    "Chevron",
    "Shell",
    "DuPont",
    "BASF",
    "3M",
    "Siemens",
    "Honeywell",
    "General Electric",
    "General Motors",
    "Ford",
    "Toyota",
    "Coca-Cola",
    "Procter & Gamble",
    "Nike",
    "Disney",
    "Walmart",
    "Target",
    "McDonald's",
    "Infosys",
    "Accenture",
    "Deloitte",
    "Epic Systems",
    "Bloomberg",
    "Capital One",
    "Bank of America",
    "Citigroup",
    "Visa",
    "Mastercard",
    "PayPal",
    "Shopify",
    "Snowflake",
    "Databricks",
    "Cloudflare",
    "Datadog",
    "Airbnb",
    "Uber",
    "Netflix",
    "Spotify",
    "Adobe",
    "Intuit",
    "LinkedIn",
    "Blue Origin",
    "Rocket Lab",
    "Anduril",
    "RTX",
    "General Dynamics",
    "BAE Systems",
    "Jacobs",
    "Fluor",
    "Kiewit",
    "John Deere",
    "Boston Scientific",
    "Stryker",
    "Intuitive Surgical",
    "Moderna",
    "Local shop",
    "Campus club",
)


def _print_row(company: str, major: str, score: int, confidence: float) -> None:
    print(f"{company}\t{major}\t{score}\t{confidence:.3f}", flush=True)


def score_pairs(pairs: list[tuple[str, str]], *, refresh: bool) -> list[tuple]:
    rows = []
    for company, major in pairs:
        score, confidence = score_company(company, major, refresh=refresh)
        _print_row(company, major, score, confidence)
        rows.append((company, major, score, confidence))
    return rows


def sanity_ok(rows: list[tuple]) -> bool:
    by = {(company, major): score for company, major, score, _ in rows}

    def get(company: str, major: str) -> int | None:
        return by.get((company, major))

    coke = get("Coca-Cola", "software")
    google = get("Google", "software")
    jane = get("Jane Street", "software")
    if coke is None or google is None or jane is None:
        return False
    if coke > min(google, jane) - 20:
        return False
    for company in ("NASA", "SpaceX"):
        aero = get(company, "aerospace")
        soft = get(company, "software")
        if aero is None or soft is None or aero <= soft:
            return False
    for major in SANITY_MAJORS:
        fieldnote = get("Fieldnote", major)
        if fieldnote is None or fieldnote > 25:
            return False
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sanity", action="store_true")
    parser.add_argument("--long", action="store_true")
    parser.add_argument("--refresh", action="store_true")
    args = parser.parse_args()

    apply_judge_key()
    jev_set, typesafe_set = judge_key_names()
    print(f"JEV_KEY set: {jev_set}")
    print(f"TYPESAFE_API_KEY set: {typesafe_set}")
    if not jev_set and not typesafe_set:
        print("No judge key is set.")
        return 1

    # One call before a batch. choose_rubric is that call when the 100-level
    # scale is accepted; otherwise the first sanity score confirms the key.
    rubric = choose_rubric()
    print(f"rubric: {rubric}")

    if args.sanity or not args.long:
        pairs = [
            (company, major) for company in SANITY_COMPANIES for major in SANITY_MAJORS
        ]
        print("company\tmajor\tscore\tconfidence")
        rows = score_pairs(pairs, refresh=args.refresh)
        print(f"sanity_ok: {sanity_ok(rows)}")
        if not args.long:
            return 0 if sanity_ok(rows) else 2

    if args.long:
        pairs = [(company, major) for company in LONG_COMPANIES for major in FIELD_IDS]
        print("company\tmajor\tscore\tconfidence")
        score_pairs(pairs, refresh=args.refresh)
    print(f"rubric_used: {current_rubric()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
