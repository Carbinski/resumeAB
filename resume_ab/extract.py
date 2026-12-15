"""Pull school, GPA, and jobs out of résumé text.

The upload path still stores the whole document. This pass is what the
friends chart and the corpus checks read: a most-recent employer, its
canonical name and prestige id, and the education block. It is local and
does not call Jev. OCR slips such as a lone ``Al`` for ``AI`` are repaired
before the headings are read.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from resume_ab.cohort import FIELD_IDS
from resume_ab.prestige import cache_key, canonical_employer

_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)"
)
_YEAR = r"(?:19|20)\d{2}\d?"
_PRESENT = r"(?:present|current|ongoing|now|till\s+date|to\s+date)"
_RANGE = re.compile(
    rf"(?ix)(?P<sm>{_MONTH})?\.?\s*(?P<sy>{_YEAR})\s*[-–—]+\s*"
    rf"(?:(?P<present>{_PRESENT})|(?P<em>{_MONTH})?\.?\s*(?P<ey>{_YEAR}))"
)
_GPA = re.compile(
    r"(?ix)\b(?:c\.?\s*g\.?\s*p\.?\s*a\.?|s\.?\s*g\.?\s*p\.?\s*a\.?|"
    r"g\.?\s*p\.?\s*a\.?|gp[eé])\s*(?:[:\-]|of)?\s*"
    r"(\d{1,2}(?:\.\d{1,2})?)\s*(?:/\s*(\d{1,2}(?:\.\d{1,2})?))?"
)
_GPA_TILL = re.compile(r"(?i)\b(\d{1,2}\.\d{1,2})\s*\(\s*till\b")
_GPA_PAREN = re.compile(r"\((\d\.\d{1,2})\)")
_GPA_BEFORE = re.compile(
    r"(?i)\(?(\d{1,2}(?:\.\d{1,2})?)\s*(?:/\s*(\d{1,2}(?:\.\d{1,2})?))?\s*c?gpa\)?"
)
_SCHOOL = re.compile(
    r"(?i)\b(?:universit\w*|colleges?|institutes?|schools?|iit|iiit|nit|bits|"
    r"fast(?:\s*-\s*nuces)?|nuces|polytechnics?|univ\.)\b"
)
_DEGREE = re.compile(
    r"(?i)\b(?:bachelor|master|ph\.?d|doctor|b\.?\s*tech|m\.?\s*tech|b\.?\s*e\b|"
    r"m\.?\s*e\b|b\.?\s*s\b|m\.?\s*s\b|b\.?\s*a\b|m\.?\s*a\b|b\.?\s*sc|m\.?\s*sc|"
    r"b\.?\s*eng|mca|bca|associate)\b"
)
_TITLE = re.compile(
    r"(?i)\b(?:intern(?:ship)?|engineer(?:ing)?|developer|researcher|analyst|"
    r"scientist|technician|specialist|founder|consultant|assistant|associate|"
    r"member|lead|manager|architect|designer|officer|sde|swe|programmer|"
    r"coordinator|tutor|contributor|instructor|freelance|admin(?:istrator)?|"
    r"advis[eo]r|banker|accountant|auditor|treasurer|director|supervisor|"
    r"operator|fellow|trainee|representative|recruiter|president|support)\b"
)
_SECONDARY = re.compile(
    r"(?i)\b(?:senior secondary|higher secondary|high school|class\s+xii\b|"
    r"class\s+xi\b|class\s+x\b|cbse|\b12th\b|\b11th\b|inter college)\b"
)
_CITIES = (
    "toronto|bengaluru|bangalore|hyderabad|chennai|mumbai|pune|noida|delhi|cupertino|"
    "gurgaon|gurugram|kolkata|ahmedabad|indore|lucknow|nagpur|trichy|"
    "tiruchirappalli|jaipur|surat|seattle|phoenix|atlanta|charlotte|tempe|"
    "madison|montreal|montréal|mississauga|glassboro|victoria|stockton|"
    "new york|ann arbor|grand rapids|lansing|morristown|fresno|providence|"
    "clemson|minneapolis|fort worth|state college|"
    "philadelphia|san diego|gainseville|gainesville|karachi|london|austin|"
    "boston|chicago|denver|houston|dallas|remote"
)
_NOISE = re.compile(
    r"(?i)\b(?:remote|hybrid|in[-\s]?office|on[-\s]?site|onsite|"
    r"offer letter|internships?|intemships?)\b"
)
_LINK_NOTE = re.compile(
    r"(?i)\s*(?:\((?:paper|code|website|video|poster|github|live|link|demo|repo)[^)]*\)|"
    r"\[(?:paper|code|website|video|poster|github|live|link|demo|repo)[^\]]*\])"
)
# A second column of dates and cities, not a second sentence.
_MARGIN_GAP = re.compile(r"[ \t]{3,}")
_GUTTER_GAP = re.compile(r"[ \t]{8,}")
_APOS_RANGE = re.compile(
    rf"(?ix)(?P<sm>{_MONTH})\.?\s*[’']\s*(?P<sy>\d{{2}}(?:\d{{2}})?)\s*[-–—]+\s*"
    rf"(?:(?P<present>{_PRESENT})|(?P<em>{_MONTH})\.?\s*[’']?\s*(?P<ey>\d{{2}}(?:\d{{2}})?))"
)
_NUM_RANGE = re.compile(
    rf"(?ix)(?P<sm>\d{{1,2}})/(?P<sy>\d{{2}}(?:\d{{2}})?)\s*[-–—]+\s*"
    rf"(?:(?P<present>{_PRESENT})|(?P<em>\d{{1,2}})/(?P<ey>\d{{2}}(?:\d{{2}})?))"
)
_MONTH_SPAN = re.compile(
    rf"(?ix)(?P<sm>{_MONTH})\.?\s*[-–—]+\s*(?P<em>{_MONTH})\.?\s*(?P<ey>{_YEAR})"
)
_TO_RANGE = re.compile(
    rf"(?ix)(?P<sm>{_MONTH})\.?\s+(?P<sy>{_YEAR})\s+to\s+"
    rf"(?:(?P<present>{_PRESENT})|(?P<em>{_MONTH})\.?\s+(?P<ey>{_YEAR}))"
)
_TO_SPAN = re.compile(
    rf"(?ix)(?P<sm>{_MONTH})\.?\s+to\s+(?P<em>{_MONTH})\.?\s+(?P<ey>{_YEAR})"
)
_OPEN_RANGE = re.compile(rf"(?ix)(?P<sm>{_MONTH})\.?\s*(?P<sy>{_YEAR})\s*[-–—]+\s*$")
_DATE_PATTERNS = (
    _RANGE,
    _APOS_RANGE,
    _NUM_RANGE,
    _MONTH_SPAN,
    _TO_RANGE,
    _TO_SPAN,
    _OPEN_RANGE,
)
_SECTIONS: tuple[tuple[str, str], ...] = (
    ("professional experience", "experience"),
    ("research experience", "experience"),
    ("work experience", "experience"),
    ("employment history", "experience"),
    ("employment", "experience"),
    ("work history", "experience"),
    ("professional summary", "other"),
    ("technical skills", "skills"),
    ("positions of responsibility", "other"),
    ("extracurriculars", "other"),
    ("extracurricular", "other"),
    ("volunteering", "other"),
    ("volunteer experience", "other"),
    ("certifications", "other"),
    ("achievements", "other"),
    ("publications", "other"),
    ("technical projects", "projects"),
    ("experience", "experience"),
    ("internships", "experience"),
    ("internship", "experience"),
    ("education", "education"),
    ("academic", "education"),
    ("projects", "projects"),
    ("research", "other"),
    ("summary", "other"),
    ("profile", "other"),
    ("skills", "skills"),
    ("awards", "other"),
    ("activities", "other"),
    ("leadership", "other"),
    ("coursework", "other"),
)
# Words that can appear in a real heading. A job line such as
# "Research Assistant, Ann Arbor" shares a prefix with a heading and must not
# close the experience section.
_HEADER_VOCAB = frozenset(
    word for name, _kind in _SECTIONS for word in name.split()
) | {
    "abilities",
    "ability",
    "achievements",
    "activities",
    "activity",
    "additional",
    "and",
    "applied",
    "attended",
    "by",
    "campus",
    "certification",
    "client",
    "co",
    "community",
    "conference",
    "conferences",
    "course",
    "courses",
    "curricular",
    "data",
    "detail",
    "details",
    "development",
    "distinction",
    "distinctions",
    "documentation",
    "engineering",
    "experiences",
    "honor",
    "honors",
    "honour",
    "honours",
    "independent",
    "industry",
    "information",
    "interest",
    "interests",
    "involvement",
    "involvements",
    "job",
    "jobs",
    "key",
    "language",
    "languages",
    "mentoring",
    "of",
    "organization",
    "organizational",
    "organisation",
    "other",
    "paper",
    "papers",
    "personal",
    "presentation",
    "presentations",
    "proficiencies",
    "proficiency",
    "program",
    "programs",
    "project",
    "qualification",
    "qualifications",
    "recognition",
    "relevance",
    "relevant",
    "science",
    "selected",
    "service",
    "software",
    "teaching",
    "training",
    "trainings",
}
_ACTION = re.compile(
    r"(?i)^(?:achieved|acquired|advised|analysed|analyzed|assisted|authored|"
    r"automated|benchmarked|built|collaborated|completed|conducted|constructed|"
    r"coordinated|created|delivered|derived|designed|developed|documented|"
    r"drove|enabled|engineered|established|evaluated|executed|expanded|"
    r"facilitated|generated|guided|hand|helped|identified|implemented|"
    r"improved|increased|interviewed|launched|led|liaised|liaising|maintained|"
    r"managed|modeled|modelled|monitored|operated|optimized|organised|"
    r"organized|owned|performed|planned|prepared|presented|produced|"
    r"programmed|proposed|provided|reduced|researched|resolved|reviewed|"
    r"ran|served|streamlined|studied|supported|synthesized|taught|tested|"
    r"tracked|trained|translated|used|utilised|utilized|worked|wrote)\b"
)
_MONTHS = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


@dataclass(frozen=True)
class Job:
    company: str | None
    title: str | None
    start: str | None
    end: str | None
    current: bool


@dataclass(frozen=True)
class ResumeExtract:
    """Fields read from one résumé. Missing pieces stay ``None``."""

    school: str | None
    gpa: str | None
    major: str
    jobs: tuple[Job, ...]
    company: str | None
    canonical_company: str
    prestige_id: str | None


def clean_ocr(text: str) -> str:
    """Repair slips that change a heading, a degree, or an employer token."""
    cleaned = text.replace("\u00a0", " ").replace("\u2011", "-")
    cleaned = cleaned.replace("\f", "\n").replace("\v", "\n")
    cleaned = re.sub(r"(?m)^[ \t]*e@\s*", "- ", cleaned)
    cleaned = re.sub(r"(?m)^[ \t]*¢+\s*", "- ", cleaned)
    cleaned = re.sub(r"(?<![A-Za-z])Al(?![A-Za-z])", "AI", cleaned)
    cleaned = re.sub(r"\bAPls\b", "APIs", cleaned)
    cleaned = re.sub(r"\bSQLAIchemy\b", "SQLAlchemy", cleaned)
    cleaned = re.sub(r"\bIntemship\b", "Internship", cleaned)
    cleaned = re.sub(r"\bIntemational\b", "International", cleaned)
    cleaned = re.sub(r"\bEngincering\b", "Engineering", cleaned)
    cleaned = re.sub(r"\bCorportation\b", "Corporation", cleaned)
    cleaned = re.sub(r"(?i)\bjo\s+b\b", "Job", cleaned)
    cleaned = re.sub(r"(?i)\bpresenet\b", "Present", cleaned)
    cleaned = re.sub(r"\bGP[eé]\b", "GPA", cleaned)
    return cleaned


def extract_resume(text: str) -> ResumeExtract:
    """Read education and experience. The most recent named employer wins."""
    cleaned = reflow_columns(clean_ocr(text))
    sections = _sections(cleaned)
    education = sections.get("education", "")
    jobs = tuple(_jobs(sections.get("experience", "")))
    company = _most_recent_company(jobs)
    major = _major(education or cleaned[:2000])
    canonical = canonical_employer(company) if company else ""
    if canonical in {"", "redacted"}:
        canonical = ""
        company = None
    return ResumeExtract(
        school=_school(education),
        gpa=_gpa(education),
        major=major,
        jobs=jobs,
        company=company,
        canonical_company=canonical,
        prestige_id=cache_key(company, major) if company else None,
    )


def _sections(text: str) -> dict[str, str]:
    buckets: dict[str, list[str]] = {"preamble": []}
    current = "preamble"
    for line in text.splitlines():
        inline = _split_inline_header(line)
        if inline:
            label, rest = inline
            current = _header_kind(label) or current
            buckets.setdefault(current, [])
            if rest:
                buckets[current].append(rest)
            continue
        kind = _header_kind(line)
        if kind:
            current = kind
            buckets.setdefault(current, [])
            continue
        buckets.setdefault(current, []).append(line)
    return {name: "\n".join(lines) for name, lines in buckets.items()}


def _split_inline_header(line: str) -> tuple[str, str] | None:
    """``Education      Yale University`` keeps the label and the school."""
    if _header_kind(line):
        return None
    match = re.match(r"^([A-Za-z][A-Za-z&/ ]{1,42}?)\s{2,}(\S.*)$", line.strip())
    if match and _header_kind(match.group(1)):
        return match.group(1).strip(), match.group(2).strip()
    return None


def _join_spaced_caps(line: str) -> str:
    """Join PDF letter-spacing. ``E DUCATION`` and ``E D U C AT I O N`` become words."""
    letters = [char for char in line if char.isalpha()]
    if not letters or any(char.islower() for char in letters):
        return line
    if len(line) > 60 or " " not in line:
        return line
    current = line
    previous = None
    while current != previous:
        previous = current
        current = re.sub(r"\b([A-Z])\s+(?=[A-Z])", r"\1", current)
    return current


def _header_kind(line: str) -> str | None:
    raw = re.sub(r"[#*`]", "", line).strip()
    raw = _join_spaced_caps(raw)
    raw = re.sub(r"\([^)]*\)", " ", raw)
    raw = re.sub(r"[\s\-–—_=.]{3,}$", "", raw).strip().strip(":").strip()
    if not raw or len(raw) > 64 or raw[:1] in "-–—•" or raw[:1].islower():
        return None
    # "Research Assistant, Dec 2025 – Present" is a role, not a heading.
    if _find_range(raw):
        return None
    key = re.sub(r"[^a-z& ]+", " ", raw.lower()).replace("&", " ")
    key = re.sub(r"\s+", " ", key).strip()
    words = [word for word in key.split() if word != "and"]
    if not words or len(words) > 8 or any(word not in _HEADER_VOCAB for word in words):
        return None
    # "Leadership & Experience" is the work block. A longer leadership heading is not.
    if (
        set(words) <= {"leadership", "experience", "experiences"}
        and "experience" in words
    ):
        return "experience"
    for name, kind in _SECTIONS:
        if key == name or key.startswith(name + " ") or key.startswith(name + "&"):
            return kind
    if key == "projects" or key.endswith(" projects") or key.endswith(" project"):
        return "projects"
    if key in {"experience", "experiences"} or key.endswith(
        (" experience", " experiences")
    ):
        return "experience"
    return None


def _prepare_dates(line: str) -> str:
    """Make arrow ranges and ``March 10, 2025`` look like ``March 2025``."""
    text = line.replace("→", " - ").replace("⇒", " - ")
    text = re.sub(r"->", " - ", text)
    text = re.sub(
        rf"(?i)\b({_MONTH})\.?\s+\d{{1,2}}(?:st|nd|rd|th)?(?:,|\s)+(?=(?:19|20)\d{{2}})",
        r"\1 ",
        text,
    )
    return text


def _strip_dates(line: str) -> str:
    text = _prepare_dates(line)
    for pattern in _DATE_PATTERNS:
        text = pattern.sub(" ", text)
    return text


def _is_margin_note(fragment: str) -> bool:
    """A right-aligned date, city, or link note, not a second column of prose."""
    text = fragment.strip().strip("|").strip()
    if not text or len(text) > 55:
        return False
    if _SCHOOL.search(text):
        return False
    # A right-aligned "GPA: 3.6/4.0" is a note. A sentence that mentions GPA is not.
    if _GPA.search(text):
        return len(text) <= 40
    if _header_kind(text):
        return False
    stripped = _strip_dates(text)
    stripped = _NOISE.sub(" ", stripped)
    stripped = re.sub(r"\s+", " ", stripped).strip(" ,|-–—/")
    if _find_range(text) and len(stripped) <= 24:
        return True
    if _location_only(text) or _place_like(text):
        return True
    if re.fullmatch(
        r"(?i)(?:remote|hybrid|onsite|on-site|in-office|github(?:\s*\d+)?|"
        r"(?:github\s*\|\s*)?live demo|\[url redacted\]|expected(?:\s+graduation)?)",
        text,
    ):
        return True
    if re.fullmatch(r"(?:19|20)\d{2}\s*[-–—]*", text.strip()):
        return True
    if re.search(r"(?i)\bexpected\b", text) and len(text) < 40:
        return True
    if (
        "," in text
        and not _TITLE.search(text)
        and not _org_marker(text)
        and re.fullmatch(
            r"[A-Z][A-Za-z.'’\-]+(?:\s+[A-Z][A-Za-z.'’\-]+)*"
            r"(?:\s*,\s*[A-Z][A-Za-z.'’\-]+(?:\s+[A-Z][A-Za-z.'’\-]+)*){1,3}",
            text,
        )
    ):
        return True
    if re.fullmatch(
        r"[A-Z][A-Za-z.'’\-]+(?:\s+[A-Z][A-Za-z.'’\-]+){0,3}"
        r"(?:,\s*[A-Z][A-Za-z.'’\-]+(?:\s+[A-Z][A-Za-z.'’\-]+){0,2})?",
        text,
    ):
        return not _TITLE.search(text) and not _org_marker(text)
    return False


def _strip_margin_notes(line: str) -> str:
    parts = _MARGIN_GAP.split(line.strip())
    if len(parts) <= 1:
        return line.strip()
    kept = [parts[0]]
    for part in parts[1:]:
        if part.strip() and not _is_margin_note(part):
            kept.append(part.strip())
    return " ".join(kept).strip()


def reflow_columns(text: str) -> str:
    """Pull a real right-hand column (education beside experience) into its own block.

    Right-aligned dates and cities stay on the line. ``_strip_margin_notes`` drops
    those later. A gutter is only a second column when the right side has prose.
    """
    lines = text.splitlines()
    gutters: list[int] = []
    for line in lines:
        for gap in _GUTTER_GAP.finditer(line):
            left = line[: gap.start()].strip()
            right = line[gap.end() :].strip()
            if len(left) < 10 or len(right) < 8:
                continue
            if re.match(r"^[-–—•●·*]", left):
                continue
            if _is_margin_note(right):
                continue
            # The right column starts at a stable index. Right-aligned dates do not.
            gutters.append(gap.end())
    if len(gutters) < 6:
        return text
    gutters.sort()
    median = gutters[len(gutters) // 2]
    band = [start for start in gutters if abs(start - median) <= 3]
    if len(band) < 6:
        return text
    gutter = round(sum(band) / len(band))
    left_lines: list[str] = []
    right_lines: list[str] = []
    for line in lines:
        gap = None
        for found in re.finditer(r"[ \t]{4,}", line):
            if abs(found.end() - gutter) <= 3:
                gap = found
                break
        if gap is None:
            left_lines.append(line.rstrip())
            right_lines.append("")
            continue
        left = line[: gap.start()].strip()
        right = line[gap.end() :].strip()
        if not left:
            left_lines.append("")
            right_lines.append(right)
            continue
        # A date or a GPA parked on the right stays with the role line.
        if _is_margin_note(right):
            left_lines.append(line.rstrip())
            right_lines.append("")
            continue
        left_lines.append(line[: gap.start()].rstrip())
        right_lines.append(right)
    right_bits = [line for line in right_lines if line and not _is_margin_note(line)]
    headerish = sum(
        1
        for line in right_bits
        if _header_kind(line)
        or re.search(
            r"(?i)\b(?:education|skills|coursework|gpa|experience|projects)\b",
            line,
        )
    )
    if len(right_bits) < 5 or headerish < 1:
        return text
    left = "\n".join(left_lines).rstrip()
    right = "\n".join(line for line in right_lines if line.strip()).rstrip()
    return f"{left}\n\n{right}"


def _jobs(section: str) -> list[Job]:
    found: list[dict] = []
    current: dict | None = None

    def flush() -> None:
        nonlocal current
        if current and (current.get("company") or current.get("title")):
            found.append(current)
        current = None

    for raw in section.splitlines():
        if not raw.strip() or _bullet(raw):
            continue
        line = _strip_md(raw)
        if _header_kind(line):
            break
        # Right-aligned dates pad a short role out past the length guard.
        if len(_strip_margin_notes(line)) > 180:
            continue
        # Wrapped bullet lines start lowercase. "emSphere" still has a capital.
        if not re.match(r"[A-Za-z0-9*]", line):
            continue
        if _is_prose(line):
            continue
        # A wrapped sentence, not "emSphere Technologies" or "iMerit" beside a city.
        compact = _strip_margin_notes(line)
        camel = bool(re.match(r"[a-z][A-Za-z0-9]*[A-Z]", compact))
        if (
            compact[:1].islower()
            and not camel
            and (
                len(compact.split()) > 4
                or compact.rstrip().endswith(".")
                or not re.search(r"[A-Z]", compact[1:])
            )
        ):
            continue
        # "Avon 2" is the employer plus a footnote mark. Read it before the
        # mark is stripped, or the name looks like a one-word city.
        noted = _footnote_company(line)
        line = re.sub(r"\s+\d$", "", line).strip()
        dates = _find_range(line)
        body = _strip_dates(_strip_margin_notes(line))
        body = _NOISE.sub(" ", body)
        body = re.sub(r"\s+", " ", body).strip(" -–—|,")
        if not body or _location_only(body):
            if dates and current and not current.get("dates"):
                current["dates"] = dates
            continue
        title, company = _split_role(body)
        if noted and (not company or _place_like(company) or _location_only(company)):
            company = noted
        if company:
            company = _clean_company(company)
        if title:
            title = _clean_title(title)
        if not (dates or title or company):
            continue
        if current and _merge(current, dates, title, company):
            if company and not current.get("company"):
                current["company"] = company
            if title and not current.get("title"):
                current["title"] = title
            if dates and not current.get("dates"):
                current["dates"] = dates
            continue
        flush()
        current = {"title": title, "company": company, "dates": dates}
    flush()
    return [_job(item) for item in found]


def _footnote_company(line: str) -> str | None:
    """``Avon 2`` in the right margin is the employer, with a PDF footnote mark."""
    parts = _MARGIN_GAP.split(line.strip())
    if len(parts) < 2:
        return None
    right = parts[-1].strip()
    if not re.search(r"\s\d$", right):
        return None
    name = re.sub(r"\s+\d$", "", right).strip(" -–—,")
    if not name or len(name.split()) > 6 or _find_range(name):
        return None
    if re.fullmatch(r"(?i)(?:github|demo|live|repo|code|paper|video|website)", name):
        return None
    if _location_only(name) or _place_like(name):
        return None
    return name


def _merge(
    current: dict,
    dates: tuple | None,
    title: str | None,
    company: str | None,
) -> bool:
    if current.get("title") and not current.get("company") and not current.get("dates"):
        return True
    if (
        current.get("title")
        and current.get("dates")
        and not current.get("company")
        and company
        and not title
    ):
        return True
    if (
        current.get("company")
        and not current.get("title")
        and not current.get("dates")
        and (title or dates)
    ):
        return True
    return False


def _job(item: dict) -> Job:
    dates = item.get("dates")
    start = end = None
    current = False
    if dates:
        start_y, start_m, end_y, end_m, current = dates
        start = _stamp(start_y, start_m)
        end = None if current else _stamp(end_y, end_m)
    return Job(
        company=item.get("company"),
        title=item.get("title"),
        start=start,
        end=end,
        current=current,
    )


def _most_recent_company(jobs: list[Job]) -> str | None:
    best: tuple[tuple[int, int, int, int], str] | None = None
    for index, job in enumerate(jobs):
        name = job.company
        if not name or _redacted(name):
            continue
        if job.current:
            key = (3, 9999, 12, -index)
        elif job.end:
            year, month = _split_stamp(job.end)
            key = (2, year, month, -index)
        elif job.start:
            year, month = _split_stamp(job.start)
            key = (2, year, month, -index)
        else:
            key = (1, 0, 0, -index)
        if best is None or key > best[0]:
            best = (key, name)
    return best[1] if best else None


def _school(section: str) -> str | None:
    college: list[str] = []
    other: list[str] = []
    for raw in section.splitlines():
        if not raw.strip() or _bullet(raw):
            continue
        line = _strip_md(raw)
        school = _school_from_line(line)
        if not school:
            continue
        if _SECONDARY.search(line):
            other.append(school)
        else:
            college.append(school)
    if college:
        return college[0]
    return other[0] if other else None


def _school_from_line(line: str) -> str | None:
    line = _strip_margin_notes(line)
    if not _SCHOOL.search(line):
        return None
    if re.search(r"(?i)illegible|withheld|redacted|degree/certificate", line):
        return None
    cleaned = _strip_dates(_GPA.sub(" ", line))
    cleaned = re.sub(
        r"(?i)\s+\b(?:expected(?:\s+graduation)?|graduated|graduation)\b.*$",
        "",
        cleaned,
    )
    parts = re.split(r"\s+[-–—|·]\s+|\s\|\s", cleaned)
    chosen = next((part for part in parts if _SCHOOL.search(part)), cleaned)
    chosen = _drop_degree_clauses(chosen)
    chosen = re.sub(r"\s+", " ", chosen).strip(" ,-|()")
    if not chosen or len(chosen) > 90 or _location_only(chosen):
        return None
    return chosen


def _drop_degree_clauses(text: str) -> str:
    school = re.search(
        r"((?:[A-Z][\w.'’-]*\s+){1,3}"
        r"(?:[Uu]niversit\w*|[Cc]olleges?|[Ii]nstitutes?|[Ss]chools?)\b"
        r"(?:\s+of\s+(?:[A-Z][\w.'’-]*\s*){1,3})?)",
        text,
    )
    if school and _DEGREE.search(text[: school.start()]):
        text = school.group(1).strip()
    pieces = [piece.strip() for piece in re.split(r",\s*", text) if piece.strip()]
    if len(pieces) > 1:
        kept: list[str] = []
        for piece in pieces:
            degree = bool(_DEGREE.search(piece)) or bool(
                re.search(r"(?i)\b(?:expected|graduated|gpa|cgpa)\b", piece)
            )
            if (
                degree
                and _SCHOOL.search(piece)
                and not any(_SCHOOL.search(item) for item in kept)
            ):
                head = re.split(
                    r"(?i)\b(?:bachelor|master|ph\.?d|b\.?\s*s\b|m\.?\s*s\b|"
                    r"b\.?\s*e\b|b\.?\s*tech|m\.?\s*tech|expected|gpa|cgpa)\b",
                    piece,
                )[0].strip(" ,-")
                if head and _SCHOOL.search(head):
                    kept.append(head)
                continue
            if degree and not _SCHOOL.search(piece):
                continue
            kept.append(piece)
        if kept:
            text = ", ".join(kept)
    text = re.sub(
        r"(?i)\s+\b(?:bachelor|master|ph\.?d|doctor|b\.?\s*s\b|m\.?\s*s\b|"
        r"b\.?\s*a\b|m\.?\s*a\b|b\.?\s*tech|m\.?\s*tech|b\.?\s*e\b|m\.?\s*e\b|"
        r"b\.?\s*sc|m\.?\s*sc|candidate)\b.*$",
        "",
        text,
    )
    text = re.sub(
        r"(?i)\s+\b(?:expected|graduated|present|current|pursuing)\b.*$", "", text
    )
    text = re.sub(rf"(?i)\s+(?:{_MONTH})\.?\s+{_YEAR}\b", "", text)
    text = re.sub(r"\s+\b(?:19|20)\d{2}\b(?:\s*[-–—]+)?\s*$", "", text)
    text = re.sub(r"\s*--\s*$", "", text)
    return re.sub(r"\s+", " ", text).strip(" ,-|()")


def _gpa(section: str) -> str | None:
    for raw in section.splitlines():
        line = _strip_md(raw)
        secondary = _SECONDARY.search(line)
        if secondary:
            head = line[: secondary.start()]
            if _GPA.search(head) or _GPA_TILL.search(head):
                line = head
            elif not (_DEGREE.search(head) or _SCHOOL.search(head)):
                continue
        match = _GPA.search(line)
        if match:
            formatted = _format_gpa(match.group(1), match.group(2))
            if formatted:
                return formatted
        till = _GPA_TILL.search(line)
        if till:
            formatted = _format_gpa(till.group(1), None)
            if formatted:
                return formatted
        if _DEGREE.search(line):
            paren = _GPA_PAREN.search(line)
            if paren:
                formatted = _format_gpa(paren.group(1), None)
                if formatted:
                    return formatted
        before = _GPA_BEFORE.search(line)
        if before:
            formatted = _format_gpa(before.group(1), before.group(2))
            if formatted:
                return formatted
        percent = re.search(
            r"(?i)\bgpa\s*[:\-]?\s*\d{1,3}(?:\.\d+)?\s*%\s*/\s*(\d\.\d{1,2})",
            line,
        )
        if percent:
            return _format_gpa(percent.group(1), None)
    return None


def _format_gpa(value: str, scale: str | None) -> str | None:
    try:
        number = float(value)
    except ValueError:
        return None
    if number <= 0 or number > 10:
        return None
    if scale:
        return f"{_trim(number)}/{_trim(float(scale))}"
    implied = 4 if number <= 4.3 else 10
    return f"{_trim(number)}/{implied}"


def _trim(number: float) -> str:
    text = f"{number:.2f}".rstrip("0").rstrip(".")
    return text


def _major(education: str) -> str:
    blob = education.lower()
    checks = (
        ("biomedical", r"biomedical|bioengineering"),
        ("aerospace", r"aerospace|aeronautical"),
        ("mechanical", r"mechanical engineering"),
        ("chemical", r"chemical engineering"),
        ("civil", r"civil engineering"),
        ("computer", r"computer engineering"),
        ("consulting", r"\bconsult"),
        ("finance", r"financ|account|econom"),
        ("electrical", r"electrical|electronics|e\s*&\s*tc"),
        (
            "software",
            r"computer science|software|cse|data science|informatics|\bit\b|mca|bca|computing",
        ),
    )
    for major, pattern in checks:
        if re.search(pattern, blob):
            return major
    return "software" if "software" in FIELD_IDS else FIELD_IDS[0]


def _split_role(line: str) -> tuple[str | None, str | None]:
    glued = re.match(r"^(\S.*?)\s?[–—](?!\s)(\S.*)$", line)
    if glued and not _find_range(line):
        left, right = glued.group(1).strip(), glued.group(2).strip()
        if (
            left
            and right
            and not _TITLE.search(left)
            and not _org_marker(right)
            and len(right.split()) <= 3
            and len(left.split()) <= 6
        ):
            return None, left
    at_role = re.match(
        r"(?i)^(.+?\b(?:intern(?:ship)?|engineer(?:ing)?|developer|researcher|"
        r"analyst|scientist|assistant|associate|consultant|manager|designer|"
        r"lead|sde|swe)\b)\s+at\s+(.+)$",
        line,
    )
    if at_role:
        company = at_role.group(2).strip(" -–—,")
        if company and len(company.split()) <= 8 and not _find_range(company):
            return _clean_title(at_role.group(1)), company
    parts = re.split(r"\s+[-–—|·•]\s+", line, maxsplit=1)
    if len(parts) == 2:
        left, right = (part.strip(" -–—|,") for part in parts)
        if _place_like(right) or re.fullmatch(
            r"(?i)virtual|remote|hybrid|onsite|on-site|in-office", right
        ):
            return _split_role(left)
        left_title = bool(_TITLE.search(left))
        right_title = bool(_TITLE.search(right))
        if left_title and not right_title:
            return _comma_role(left, right)
        if right_title and not left_title:
            return _clean_title(right), left
        if not left_title and not right_title and left:
            return None, left
        return _clean_title(left), right
    return _comma_role(line, None)


def _comma_role(line: str, company: str | None) -> tuple[str | None, str | None]:
    if company is None and "," in line:
        left, right = (part.strip() for part in line.rsplit(",", 1))
        if (
            left
            and right
            and _TITLE.search(right)
            and not _TITLE.search(left)
            and not _place_like(right)
        ):
            return _clean_title(right), left
        if _org_marker(right) and not _TITLE.search(right):
            # "FlowSafe, Inc. (Dresser)" is one employer. The suffix is not the name.
            suffix = re.sub(r"\([^)]*\)", " ", right)
            suffix = re.sub(r"\s+", " ", suffix).strip(" .")
            if re.fullmatch(
                r"(?i)(?:inc|incorporated|ltd|limited|llc|llp|corp|corporation|"
                r"co|company|pvt|plc|gmbh)",
                suffix,
            ):
                return None, line
            title = _clean_title(left) if _TITLE.search(left) else None
            return title, right
        if (
            re.fullmatch(r"(?i)cook|cashier|server|barista|clerk|driver", right)
            and left
        ):
            return _clean_title(right), left
    if company is None and "," in line and _TITLE.search(line.split(",", 1)[0]):
        parts = [part.strip() for part in line.split(",") if part.strip()]
        chosen = _company_part(parts[1:])
        if chosen:
            return _clean_title(parts[0]), chosen
    if company is None:
        embedded = re.match(
            r"(?i)^(.+?\b(?:inc|ltd|limited|llc|pvt|labs|corp)\.?)\s+(.+)$",
            line,
        )
        if embedded and _TITLE.search(embedded.group(2)):
            return _clean_title(embedded.group(2)), embedded.group(1)
        first, _, rest = line.partition(" ")
        if (
            rest
            and re.search(r"[A-Z]", first[1:])
            and _TITLE.search(rest)
            and not _TITLE.search(first)
        ):
            return _clean_title(rest), first
    if _TITLE.search(line) and not _org_marker(line):
        return _clean_title(line), company
    if company:
        return None, company
    if _orgish(line):
        return None, line
    return None, None


def _company_part(parts: list[str]) -> str | None:
    named: list[str] = []
    plain: list[str] = []
    for part in parts:
        if _place_like(part) or re.fullmatch(r"[A-Z]{2}", part):
            continue
        if (
            re.search(r"\d|[A-Z]{2,}", part)
            or _org_marker(part)
            or len(part.split()) > 2
        ):
            named.append(part)
        else:
            plain.append(part)
    if named:
        return named[0]
    return plain[0] if plain else None


def _org_marker(line: str) -> bool:
    return bool(
        re.search(r"(?i)\b(?:inc|ltd|llc|pvt|labs|corp|corporation|university)\b", line)
    )


def _orgish(line: str) -> bool:
    if _location_only(line) or line.count(",") > 3:
        return False
    words = line.split()
    return 0 < len(words) <= 12 and bool(re.search(r"[A-Za-z]", line))


def _clean_company(value: str) -> str | None:
    cleaned = re.sub(r"(?i)\[URL REDACTED\]", " ", value)
    cleaned = _LINK_NOTE.sub(" ", cleaned)
    cleaned = re.sub(r"\([^)]*\)", " ", cleaned)
    cleaned = re.sub(
        r"(?i)^(?:company|employer|organization|organisation)\s*[:\-]?\s+(?=[A-Z])",
        "",
        cleaned,
    )
    cleaned = re.sub(r"(?i)^franchisee\s+(?=[A-Z])", "", cleaned)
    cleaned = _NOISE.sub(" ", cleaned)
    cleaned = re.sub(r"(?i),\s*(?:India|USA|Canada)\b\.?$", "", cleaned)
    cleaned = re.sub(
        r"(?i)\s+\b(?:summer|winter|fall|spring|autumn)\b$",
        "",
        cleaned,
    )
    cleaned = _strip_trailing_state(cleaned)
    cleaned = _strip_city(cleaned)
    cleaned = _strip_comma_place(cleaned)
    cleaned = re.sub(rf"(?i)\s+(?:view\s+)?(?:{_MONTH})\.?\s+{_YEAR}\b.*$", "", cleaned)
    cleaned = re.sub(
        r"(?i)^(.+?)\s+([A-Z][a-z]+),\s*[A-Z]{2}$",
        lambda match: (
            match.group(1)
            if not re.fullmatch(
                r"(?i)(?:city|university|college|institute) of", match.group(1).strip()
            )
            else match.group(0)
        ),
        cleaned.strip(),
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—|,.;()[]")
    if _department(cleaned) or _implausible(cleaned):
        return None
    if not cleaned or _location_only(cleaned) or _redacted(cleaned):
        return None
    if len(cleaned) > 80:
        return None
    return cleaned


def _clean_title(value: str) -> str | None:
    cleaned = re.sub(rf"(?i),?\s+(?:{_CITIES})\b(?:\s*,?\s*[A-Za-z.]+)?$", "", value)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—|,")
    if not cleaned or len(cleaned) > 80:
        return None
    return cleaned


def _location_only(line: str) -> bool:
    text = line.strip()
    if re.fullmatch(rf"(?i)(?:{_CITIES})(?:\s*,\s*[A-Za-z.]+)?", text):
        return True
    match = re.fullmatch(r"([A-Za-z .'-]{2,40}),\s*[A-Z]{2}", text)
    if match:
        words = match.group(1).split()
        if len(words) == 1:
            return True
        if len(words) == 2 and words[0].lower() in {
            "san",
            "new",
            "los",
            "fort",
            "st",
            "st.",
            "mount",
            "lake",
        }:
            return True
    if re.fullmatch(rf"(?i)(?:{_CITIES}),\s*(?:India|Canada|USA)", text):
        return True
    return False


def _place_like(text: str) -> bool:
    if _location_only(text):
        return True
    return bool(re.fullmatch(r"(?i)[A-Za-z]+,\s*[A-Z]{2}", text.strip()))


_KEEP_TRAIL = {"AI", "ML", "IT", "UX", "QA", "OS", "UI"}


def _implausible(value: str) -> bool:
    words = [word.lower() for word in re.findall(r"[A-Za-z]+", value)]
    generic = {
        "systems",
        "programming",
        "software",
        "computer",
        "science",
        "engineering",
        "data",
        "development",
        "research",
        "algorithm",
        "algorithms",
    }
    if words and all(word in generic for word in words):
        return True
    if re.search(r"(.)\1{3,}", value, re.I):
        return True
    if ";" in value or value.count(",") >= 2:
        return True
    if re.fullmatch(
        r"(?i)(?:python|java|javascript|typescript|golang|rust|kotlin|swift|ruby|php|scala|c\+\+|c#)",
        value.strip(),
    ):
        return True
    if words and all(word in {"ai", "ml", "a", "i"} for word in words):
        return True
    org = re.search(
        r"(?i)\b(?:lab|laboratory|university|institute|inc|ltd|llc|corp)\b", value
    )
    if re.search(r"(?i)\b(?:research|algorithm)\b", value) and not org:
        return True
    return len(value.split()) > 10


def _department(value: str) -> bool:
    if _org_marker(value) or re.search(
        r"(?i)\b(?:school|university|institute|lab|labs)\b", value
    ):
        return False
    return bool(
        re.fullmatch(
            r"(?i)[A-Za-z &]+(?:science|engineering|mathematics|informatics)",
            value.strip(),
        )
    )


def _strip_comma_place(text: str) -> str:
    """Drop a trailing ``, City`` that survived the right margin."""
    match = re.search(
        r",\s*([A-Z][A-Za-z.'’\-]+(?:\s+[A-Z][A-Za-z.'’\-]+){0,3})$",
        text,
    )
    if not match:
        return text
    place = match.group(1)
    if _TITLE.search(place) or _org_marker(place) or _SCHOOL.search(place):
        return text
    remain = text[: match.start()].strip(" ,")
    if not remain or re.fullmatch(
        r"(?i)(?:city|university|college|institute) of", remain
    ):
        return text
    if len(remain) < 2:
        return text
    return remain


def _strip_city(text: str) -> str:
    match = re.search(rf"(?i),?\s+(?:{_CITIES})\b(?:\s*,?\s*[A-Za-z.]+)?$", text)
    if not match:
        return text
    remain = text[: match.start()].strip(" ,")
    if re.fullmatch(r"(?i)(?:city|university|college|institute) of", remain):
        return text
    if re.search(r"(?i)\b(?:of|at|de|du)$", remain):
        return text
    if len(remain.split()) < 1:
        return text
    return remain


def _strip_trailing_state(text: str) -> str:
    match = re.search(r"(?i),?\s+([A-Z]{2}|U\.?\s*P\.?|India|USA|Canada)\b\.?$", text)
    if not match:
        return text
    token = re.sub(r"[^A-Za-z]", "", match.group(1)).upper()
    if token in _KEEP_TRAIL:
        return text
    return text[: match.start()]


def _bullet(line: str) -> bool:
    stripped = line.lstrip()
    if stripped.startswith("**"):
        return False
    return bool(re.match(r"^(?:[-–—•●·]|\*\s|e@|¢)", stripped))


def _strip_md(line: str) -> str:
    return re.sub(r"[*#]", "", line).strip()


def _redacted(value: str) -> bool:
    return value.strip("[] ").lower() == "redacted"


def _find_range(line: str) -> tuple[int, int, int, int, bool] | None:
    line = _prepare_dates(line)
    match = _RANGE.search(line)
    if match:
        built = _range_from_match(match, numeric=False, span=False)
        if built:
            return built
    for pattern, numeric, span in (
        (_APOS_RANGE, False, False),
        (_NUM_RANGE, True, False),
        (_TO_RANGE, False, False),
        (_MONTH_SPAN, False, True),
        (_TO_SPAN, False, True),
    ):
        match = pattern.search(line)
        if not match:
            continue
        built = _range_from_match(match, numeric=numeric, span=span)
        if built:
            return built
    open_ended = _OPEN_RANGE.search(line.strip())
    if open_ended:
        year = _flex_year(open_ended.group("sy"))
        if year:
            return (year, _month(open_ended.group("sm")), year, 0, True)
    return None


def _is_prose(line: str) -> bool:
    """A bullet sentence that lost its marker, not a role or an employer."""
    words = re.findall(r"[A-Za-z0-9’']+", line)
    # A dated employer line can be long. A dated bullet still starts with a verb.
    if _find_range(line) and not _ACTION.match(line):
        return False
    if _ACTION.match(line) and len(words) >= 7 and not _org_marker(line):
        return True
    if (
        re.match(r"\d", line)
        and len(words) >= 6
        and not _org_marker(line)
        and not _TITLE.search(line)
        and not _find_range(line)
    ):
        return True
    if len(words) >= 14 and not _org_marker(line) and not _TITLE.search(line):
        return True
    if line.rstrip().endswith(".") and len(words) >= 8 and not _org_marker(line):
        return True
    return False


def _range_from_match(
    match: re.Match[str], *, numeric: bool, span: bool
) -> tuple[int, int, int, int, bool] | None:
    present = bool(match.groupdict().get("present"))
    start_month = _month_value(match.groupdict().get("sm"), numeric=numeric)
    end_month = _month_value(match.groupdict().get("em"), numeric=numeric)
    if span:
        end_year = _flex_year(match.groupdict().get("ey"))
        if end_year is None:
            return None
        start_year = end_year - 1 if end_month and start_month > end_month else end_year
        return (start_year, start_month, end_year, end_month, False)
    start_year = _flex_year(match.groupdict().get("sy"))
    if start_year is None:
        return None
    end_token = match.groupdict().get("ey")
    end_year = (
        start_year
        if present or not end_token
        else _flex_year(end_token, near=start_year)
    )
    if end_year is None:
        return None
    return (
        start_year,
        start_month,
        end_year,
        0 if present else end_month,
        present,
    )


def _flex_year(token: str | None, near: int | None = None) -> int | None:
    if not token:
        return None
    token = token.strip("’' ")
    if len(token) == 2 and token.isdigit():
        year = int(token)
        return 2000 + year if year <= 69 else 1900 + year
    return _year(token, near=near)


def _month_value(token: str | None, *, numeric: bool) -> int:
    if not token:
        return 0
    if numeric or token.isdigit():
        value = int(token)
        return value if 1 <= value <= 12 else 0
    return _month(token)


def _year(token: str, near: int | None = None) -> int | None:
    if len(token) == 4:
        year = int(token)
        return year if 1970 <= year <= 2036 else None
    if len(token) != 5:
        return None
    candidates = []
    for index in range(5):
        trimmed = token[:index] + token[index + 1 :]
        if not trimmed.isdigit():
            continue
        year = int(trimmed)
        if 1990 <= year <= 2036:
            candidates.append(year)
    if not candidates:
        return None
    if near is None:
        return max(candidates)
    return min(candidates, key=lambda year: (year < near, abs(year - near)))


def _month(token: str | None) -> int:
    if not token:
        return 0
    return _MONTHS.get(token[:3].lower(), 0)


def _stamp(year: int, month: int) -> str:
    if month:
        return f"{year:04d}-{month:02d}"
    return f"{year:04d}"


def _split_stamp(stamp: str) -> tuple[int, int]:
    year, _, month = stamp.partition("-")
    return int(year), int(month or 0)
