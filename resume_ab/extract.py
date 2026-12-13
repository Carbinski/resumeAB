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
    r"(?ix)\b(?:c\.?\s*g\.?\s*p\.?\s*a\.?|g\.?\s*p\.?\s*a\.?|gp[eé])\s*[:\-]?\s*"
    r"(\d{1,2}(?:\.\d{1,2})?)\s*(?:/\s*(\d{1,2}(?:\.\d{1,2})?))?"
)
_GPA_TILL = re.compile(r"(?i)\b(\d{1,2}\.\d{1,2})\s*\(\s*till\b")
_GPA_PAREN = re.compile(r"\((\d\.\d{1,2})\)")
_GPA_BEFORE = re.compile(
    r"(?i)\(?(\d{1,2}(?:\.\d{1,2})?)\s*(?:/\s*(\d{1,2}(?:\.\d{1,2})?))?\s*c?gpa\)?"
)
_SCHOOL = re.compile(
    r"(?i)\b(?:universit\w*|colleges?|institutes?|schools?|iit|iiit|nit|bits)\b"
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
    r"coordinator|tutor)\b"
)
_SECONDARY = re.compile(
    r"(?i)\b(?:senior secondary|higher secondary|high school|class\s+x|cbse|"
    r"\b12th\b|\b11th\b|inter college)\b"
)
_CITIES = (
    "toronto|bengaluru|bangalore|hyderabad|chennai|mumbai|pune|noida|delhi|cupertino|"
    "gurgaon|gurugram|kolkata|ahmedabad|indore|lucknow|nagpur|trichy|"
    "tiruchirappalli|jaipur|surat|seattle|phoenix|atlanta|charlotte|tempe|"
    "madison|montreal|montréal|mississauga|glassboro|victoria|stockton|"
    "philadelphia|san diego|gainseville|gainesville|karachi|london|austin|"
    "boston|chicago|denver|houston|dallas|remote"
)
_NOISE = re.compile(
    r"(?i)\b(?:remote|hybrid|in[-\s]?office|on[-\s]?site|onsite|"
    r"offer letter|internships?|intemships?)\b"
)
_LINK_NOTE = re.compile(
    r"(?i)\s*\((?:paper|code|website|video|poster|github|live|link)[^)]*\)"
)
_SECTIONS: tuple[tuple[str, str], ...] = (
    ("professional experience", "experience"),
    ("work experience", "experience"),
    ("employment history", "experience"),
    ("professional summary", "other"),
    ("technical skills", "skills"),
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
    cleaned = re.sub(r"(?m)^[ \t]*e@\s*", "- ", cleaned)
    cleaned = re.sub(r"(?m)^[ \t]*¢+\s*", "- ", cleaned)
    cleaned = re.sub(r"(?<![A-Za-z])Al(?![A-Za-z])", "AI", cleaned)
    cleaned = re.sub(r"\bAPls\b", "APIs", cleaned)
    cleaned = re.sub(r"\bSQLAIchemy\b", "SQLAlchemy", cleaned)
    cleaned = re.sub(r"\bIntemship\b", "Internship", cleaned)
    cleaned = re.sub(r"\bIntemational\b", "International", cleaned)
    cleaned = re.sub(r"\bEngincering\b", "Engineering", cleaned)
    cleaned = re.sub(r"\bGP[eé]\b", "GPA", cleaned)
    return cleaned


def extract_resume(text: str) -> ResumeExtract:
    """Read education and experience. The most recent named employer wins."""
    cleaned = clean_ocr(text)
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
        kind = _header_kind(line)
        if kind:
            current = kind
            buckets.setdefault(current, [])
            continue
        buckets.setdefault(current, []).append(line)
    return {name: "\n".join(lines) for name, lines in buckets.items()}


def _header_kind(line: str) -> str | None:
    raw = re.sub(r"[#*`]", "", line).strip().strip(":").strip()
    if not raw or len(raw) > 48 or raw[:1] in "-–—•":
        return None
    key = re.sub(r"[^a-z& ]+", "", raw.lower())
    key = re.sub(r"\s+", " ", key).strip()
    for name, kind in _SECTIONS:
        if key == name or key.startswith(name + " ") or key.startswith(name + "&"):
            return kind
    if key == "projects" or key.endswith(" projects"):
        return "projects"
    if key in {"experience", "experiences"} or key.endswith(
        (" experience", " experiences")
    ):
        return "experience"
    return None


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
        if len(line) > 180:
            continue
        # Wrapped bullet lines start lowercase. "emSphere" still has a capital.
        if not re.match(r"[A-Za-z0-9*]", line):
            continue
        # A wrapped sentence, not "emSphere Technologies" or "i4nnova Ltd".
        if line[:1].islower() and (
            len(line.split()) > 4 or not re.search(r"[A-Z]", line[1:])
        ):
            continue
        line = re.sub(r"\s+\d$", "", line).strip()
        dates = _find_range(line)
        body = _RANGE.sub(" ", line)
        body = _NOISE.sub(" ", body)
        body = re.sub(r"\s+", " ", body).strip(" -–—|,")
        if not body or _location_only(body):
            if dates and current and not current.get("dates"):
                current["dates"] = dates
            continue
        title, company = _split_role(body)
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
    if not _SCHOOL.search(line):
        return None
    if re.search(r"(?i)illegible|withheld|redacted", line):
        return None
    cleaned = _GPA.sub(" ", line)
    cleaned = _RANGE.sub(" ", cleaned)
    parts = re.split(r"\s+[-–—|]\s+|\s\|\s", cleaned)
    chosen = next((part for part in parts if _SCHOOL.search(part)), cleaned)
    chosen = re.sub(
        r"(?i)^.*\b(?:bachelor|master|b\.?\s*tech|m\.?\s*tech)\b[^,]*,\s*",
        "",
        chosen,
    )
    chosen = re.sub(r"(?i)\s+expected\b.*$", "", chosen)
    chosen = re.sub(r"\s+", " ", chosen).strip(" ,-|()")
    if not chosen or len(chosen) > 90 or _location_only(chosen):
        return None
    return chosen


def _gpa(section: str) -> str | None:
    for raw in section.splitlines():
        if _SECONDARY.search(raw):
            continue
        line = _strip_md(raw)
        match = _GPA.search(line)
        if match:
            return _format_gpa(match.group(1), match.group(2))
        till = _GPA_TILL.search(line)
        if till:
            return _format_gpa(till.group(1), None)
        before = _GPA_BEFORE.search(line)
        if before and _DEGREE.search(line):
            return _format_gpa(before.group(1), before.group(2))
        if _DEGREE.search(line):
            paren = _GPA_PAREN.search(line)
            if paren:
                return _format_gpa(paren.group(1), None)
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
    parts = re.split(r"\s+[-–—|]\s+", line, maxsplit=1)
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
        if _org_marker(right) and not _TITLE.search(right):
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
    cleaned = _NOISE.sub(" ", cleaned)
    cleaned = re.sub(r"(?i),\s*(?:India|USA|Canada)\b\.?$", "", cleaned)
    cleaned = re.sub(
        r"(?i)\s+\b(?:summer|winter|fall|spring|autumn)\b$",
        "",
        cleaned,
    )
    cleaned = _strip_trailing_state(cleaned)
    cleaned = _strip_city(cleaned)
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
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—|,.;")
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


def _strip_city(text: str) -> str:
    match = re.search(rf"(?i),?\s+(?:{_CITIES})\b(?:\s*,?\s*[A-Za-z.]+)?$", text)
    if not match:
        return text
    remain = text[: match.start()].strip(" ,")
    if re.fullmatch(r"(?i)(?:city|university|college|institute) of", remain):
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
    match = _RANGE.search(line)
    if not match:
        return None
    start_year = _year(match.group("sy"))
    if start_year is None:
        return None
    present = bool(match.group("present"))
    end_token = match.group("ey")
    end_year = (
        start_year if present or not end_token else _year(end_token, near=start_year)
    )
    if end_year is None:
        return None
    return (
        start_year,
        _month(match.group("sm")),
        end_year,
        0 if present else _month(match.group("em")),
        present,
    )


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
