"""Résumé field extraction. Corpus checks stay loose on purpose."""

from __future__ import annotations

import csv
import re
from pathlib import Path

from resume_ab.extract import extract_resume
from resume_ab.load import load_resumes
from resume_ab.prestige import canonical_employer

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests" / "fixtures" / "cs"


def test_a_markdown_resume_keeps_the_latest_named_employer():
    text = """
## EDUCATION
**University of California, San Diego**
M.S. Computer Science and Engineering. GPA: 4.00/4.00
Sep. 2024 – Mar. 2026

## EXPERIENCE
**Software Development Engineer Intern – Amazon Web Services (AWS)**
Seattle, WA
Jun. 2022 – Sep. 2022

**Graduate Student Researcher – Jacobs School of Engineering**
San Diego, CA
Sep. 2024 – Mar. 2026
"""
    fact = extract_resume(text)
    assert fact.school == "University of California, San Diego"
    assert fact.gpa == "4/4"
    assert fact.company == "Jacobs School of Engineering"
    assert fact.canonical_company == "jacobs school of engineering"
    assert fact.prestige_id == "jacobs school of engineering|software"
    assert fact.jobs[0].end == "2022-09"


def test_indian_fresher_lines_and_ocr():
    text = """
EDUCATION
B.Tech, Computer Science & Engineering — Raipur Institute of Technology | CGPA: 8.2/10 2023 - 2027

EXPERIENCE
DevOps Engineer Intern — Vaidsys Technologies Jan 2026 - Feb 2026
- Built CI/CD pipelines

Software Developer
PyxisBlu Solutions Pvt. Ltd. - in-office June 2026 — present
"""
    fact = extract_resume(text)
    assert fact.school == "Raipur Institute of Technology"
    assert fact.gpa == "8.2/10"
    assert fact.company == "PyxisBlu Solutions Pvt. Ltd"
    assert fact.canonical_company == "pyxisblu solutions"
    cleaned = extract_resume(
        "EXPERIENCE\nIntern — Agentic Al Labs Jan 2024 - May 2024\n"
    )
    assert cleaned.company == "Agentic AI Labs"


def test_title_then_company_and_a_present_role():
    text = """
EXPERIENCE
Application Developer Intern Apr. 2026 — Present
Food For Good Toronto, ON
- Built a backend.

Front-End Developer Apr. 2025 — Jun. 2025
Checklick Toronto, ON
"""
    fact = extract_resume(text)
    assert fact.company == "Food For Good"
    assert fact.canonical_company == "food for good"
    assert any(job.company == "Checklick" for job in fact.jobs)


def test_company_before_title_and_gpa_before_the_label():
    text = """
Education
Girijananda Chowdhury University — Master of Computer Applications (8.14 CGPA) 2024 — 2026
EXPERIENCE
Tata Consultancy Services - TCS Bangalore, Karnataka
Product Engineer Jun 2025 — Present
- Built APIs.
"""
    fact = extract_resume(text)
    assert fact.gpa == "8.14/10"
    assert "Girijananda" in (fact.school or "")
    assert fact.canonical_company == "tcs"


def test_experiences_heading_and_a_cook_title():
    text = """
## EXPERIENCES
**Mobile Klinik** — Mobile Device Repair Technician
Mississauga, ON
Feb. 2026 – Aug. 2026

## WORK EXPERIENCE
**Jul. 2022 – Aug. 2024** — McDonald’s, Cook
Helped with preparing meals.
"""
    # Two headings: the later work block is a second experience section and replaces
    # the bucket only if we append. Both should be visible; the cook role is older.
    fact = extract_resume(text)
    names = {job.company for job in fact.jobs}
    assert "Mobile Klinik" in names
    assert fact.canonical_company == "mobile klinik"
    mcdonalds = extract_resume(
        "## WORK EXPERIENCE\n**Jul. 2022 – Aug. 2024** — McDonald’s, Cook\n"
    )
    assert mcdonalds.canonical_company == "mcdonalds"


def test_spaced_headings_margin_cities_and_footnote_employers():
    spaced = extract_resume(
        """
E XPERIENCE
Software Engineer Intern                                                                         Jun 2026 – Jul 2026
Tata Technologies Limited                                                                        Jamshedpur, Jharkhand

E DUCATION
Sikkim Manipal Institute of Technology                                                           Jul 2024 – Jul 2028
Bachelor of Technology in Computer Science
CGPA: 7.33/10
"""
    )
    assert spaced.canonical_company == "tata technologies"
    assert "Sikkim Manipal" in (spaced.school or "")
    assert spaced.gpa == "7.33/10"

    ruled = extract_resume(
        """
EXPERIENCE –––––––––––––––––––––––––––––––––––––––––––––––––
Google – Software Engineering Intern                                           May 2025 – Aug 2025
"""
    )
    assert ruled.canonical_company == "google"

    team = extract_resume(
        """
PROFESSIONAL EXPERIENCE
Google—Photos                                                                            Cambridge, MA
Incoming Software Engineering Intern                                                  August 2026 – Present
"""
    )
    assert team.canonical_company == "google"

    noted = extract_resume(
        """
EXPERIENCE
Software Engineering Intern — June 2026 - Sep 2026 — Bristol, UK                                                  Avon 2
"""
    )
    assert noted.canonical_company == "avon"


def test_apostrophe_years_and_a_college_gpa_beside_class_xii():
    fact = extract_resume(
        """
Education
Vellore Institute of Technology Sep’22 – Jun’26
B.Tech. in Computer Science Engineering CGPA: 9.18
Class XII: 98%
Experience
Software Developer Intern at Sooru.AI May’25 – Dec’25
"""
    )
    assert fact.canonical_company == "sooru"
    assert "Vellore" in (fact.school or "")
    assert fact.gpa == "9.18/10"


def _clean_school(school: str | None) -> bool:
    if not school:
        return False
    if re.search(r"\b(?:19|20)\d{2}\b", school):
        return False
    if re.search(r"gpa|cgpa", school, re.I):
        return False
    return not re.search(r"\d\.\d{1,2}\s*/\s*\d", school)


def test_a_suffix_in_the_margin_stays_on_the_employer():
    gap = " " * 40
    fact = extract_resume(
        "EXPERIENCE\n"
        f"FlowSafe, Inc. (Dresser Utility Solutions){gap}Orchard Park, NY\n"
        f"Industrial Engineering Intern{gap}May 2026 – Present\n"
    )
    assert fact.canonical_company == "flowsafe"


def test_an_arrow_date_with_a_day_names_the_employer():
    fact = extract_resume(
        "EXPERIENCE\n"
        "Software Developer – Ames National Laboratory March 10, 2025 → Current\n"
    )
    assert fact.canonical_company == "ames national laboratory"
    assert fact.jobs[0].current
    assert fact.jobs[0].start == "2025-03"


def test_an_inline_education_label_keeps_the_school_and_gpa():
    fact = extract_resume(
        "Education        Yale University                                  2023 -\n"
        "                 BA Economics and Mathematics. 4.0/4.0 GPA.\n"
    )
    assert fact.school == "Yale University"
    assert fact.gpa == "4/4"


def test_a_padded_employer_line_is_not_dropped():
    title = "Senior AI Data Specialist" + " " * 90 + "Jan. 2018 – Present"
    company = "iMerit Technology" + " " * 90 + "New Orleans, LA"
    fact = extract_resume(f"EXPERIENCE\n{title}\n{company}\n")
    assert fact.canonical_company == "imerit technology"


def test_leadership_and_experience_is_still_a_job_section():
    fact = extract_resume(
        "LEADERSHIP & EXPERIENCE\n"
        "Bank of America June 2026 - August 2026\n"
        "Finance Management Analyst Program Intern Charlotte, NC\n"
    )
    assert fact.canonical_company == "bank of america"


def test_cs_corpus_extracts_without_crashing():
    loaded = load_resumes(CORPUS)
    assert len(loaded) == 181
    companies = 0
    schools = 0
    gpas = 0
    for path, document in loaded:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://|www\.|github\.com/\S+", text, re.I)
        assert not re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text)
        fact = extract_resume(document.text)
        assert isinstance(fact.canonical_company, str)
        assert fact.prestige_id is None or "|" in fact.prestige_id
        companies += bool(fact.company)
        schools += bool(fact.school)
        gpas += bool(fact.gpa)
    # Floors, not a gold file. A parser that stops reading headings falls through.
    assert companies >= 150
    assert schools >= 140
    assert gpas >= 100


def test_most_recent_employers_usually_match_the_index():
    loaded = {path.name: document for path, document in load_resumes(CORPUS)}
    recent = 0
    any_job = 0
    listed = 0
    original_recent = 0
    original_any = 0
    original_listed = 0
    original_schools = 0
    original_gpas = 0
    with (CORPUS / "index.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 181
    assert {row["source_type"] for row in rows} >= {
        "reddit",
        "portfolio",
        "github",
        "hn",
        "hacker-news",
    }
    assert all(row["why_noise"] for row in rows if int(row["number"]) >= 169)
    for row in rows:
        number = int(row["number"])
        names = [
            part.strip() for part in row["companies_listed"].split(";") if part.strip()
        ]
        fact = extract_resume(loaded[f"{number:03d}.txt"].text)
        if number <= 168:
            original_schools += _clean_school(fact.school)
            original_gpas += bool(fact.gpa)
        if not names:
            continue
        listed += 1
        known = {canonical_employer(name) for name in names}
        known.discard("")
        hit = fact.canonical_company in known
        any_hit = any(canonical_employer(job.company) in known for job in fact.jobs)
        recent += hit
        any_job += any_hit
        if number <= 168:
            original_listed += 1
            original_recent += hit
            original_any += any_hit
    # The index is not a complete job history. A later real employer can miss it.
    assert listed >= 160
    assert recent >= 140
    assert any_job >= 160
    # Résumés 1–168 are the previous corpus. The noise rows must not pull them down.
    assert original_listed == 158
    assert original_recent >= 142
    assert original_any >= 155
    assert original_schools >= 148
    assert original_gpas >= 102


def test_noncs_corpus_extracts_without_crashing():
    corpus = ROOT / "tests" / "fixtures" / "noncs"
    loaded = load_resumes(corpus)
    assert len(loaded) == 124
    companies = 0
    schools = 0
    clean = 0
    gpas = 0
    for path, document in loaded:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://|www\.|github\.com/\S+", text, re.I)
        assert not re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", text)
        fact = extract_resume(document.text)
        assert isinstance(fact.canonical_company, str)
        companies += bool(fact.company)
        schools += bool(fact.school)
        clean += _clean_school(fact.school)
        gpas += bool(fact.gpa)
    with (corpus / "index.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert len(rows) == 124
    assert {"field", "major", "why_noise"} <= set(rows[0])
    recent = 0
    any_job = 0
    by_name = {path.name: document for path, document in loaded}
    for row in rows:
        names = [
            part.strip() for part in row["companies_listed"].split(";") if part.strip()
        ]
        assert names
        known = {canonical_employer(name) for name in names}
        known.discard("")
        fact = extract_resume(by_name[f"{int(row['number']):03d}.txt"].text)
        recent += fact.canonical_company in known
        any_job += any(canonical_employer(job.company) in known for job in fact.jobs)
    assert companies >= 100
    assert schools >= 120
    assert clean >= 120
    assert gpas >= 90
    assert recent >= 48
    assert any_job >= 95


def test_example_chart_companies_come_from_the_corpus():
    source = (ROOT / "web" / "lib" / "sampleFriends.ts").read_text(encoding="utf-8")
    assert "reddit.com" not in source
    assert "http" not in source
    shown = re.findall(r'company: "([^"]+)"', source)
    assert len(shown) >= 40
    found: set[str] = set()
    corpus_text = []
    for corpus in (CORPUS, ROOT / "tests" / "fixtures" / "noncs"):
        for path, document in load_resumes(corpus):
            corpus_text.append(path.read_text(encoding="utf-8").lower())
            fact = extract_resume(document.text)
            if fact.canonical_company:
                found.add(fact.canonical_company)
            for job in fact.jobs:
                if job.company:
                    found.add(canonical_employer(job.company))
        with (corpus / "index.csv").open(encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                for part in row["companies_listed"].split(";"):
                    name = part.strip()
                    if name:
                        found.add(canonical_employer(name))
    blob = "\n".join(corpus_text)
    for company in shown:
        key = canonical_employer(company)
        assert key in found or company.lower() in blob
