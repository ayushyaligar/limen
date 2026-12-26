"""Reed adapter: UK job ads with salaries (reed.co.uk Jobseeker API, free key).

    GET https://www.reed.co.uk/api/1.0/search?keywords=...&resultsToTake=100&resultsToSkip=0
    Basic auth: the key as the user name, empty password. REED_API_KEY in .env.

Different from the other sources in two ways:
  * It is a search over one big site, not one board per company. Each "board" is a
    search phrase, and the employer comes from the job itself (employer_of).
  * It covers all kinds of UK employers, not the tech companies we track. It is
    used for salaries only; the demand map leaves it out.

We ask for permanent, full-time jobs so the salary is a yearly one: the search
results don't say whether a contractor's 500 is per day.
"""

from __future__ import annotations

import os
import re
import time
from datetime import UTC, datetime

import httpx
from dotenv import dotenv_values

from pipelines.common.db import REPO_ROOT
from pipelines.common.geo import Place, resolve_location
from pipelines.common.model import Posting
from pipelines.common.roles import is_tech_title
from pipelines.common.source import Source
from pipelines.common.text import html_to_text

NAME = "reed"
SEARCH_URL = "https://www.reed.co.uk/api/1.0/search"
PAGE = 100  # the most Reed returns at once
MAX_PAGES = 4  # per search: about 100 requests a day in total
MIN_YEARLY, MAX_YEARLY = 14_000, 400_000  # outside this it isn't a yearly salary

# "Engineer" on a general job site is mostly boilers and lifts, so a title must
# also say something about software, data or computers.
SOFTWARE = re.compile(
    r"software|\bdeveloper\b|programmer|devops|devsecops|\bsre\b|site reliability|"
    r"data (?:scien\w*|engineer\w*|analyst|architect|platform)|machine learning|\bml\b|\bai\b|"
    r"\bcloud\b|back[- ]?end|front[- ]?end|full[- ]?stack|\bios\b|\bandroid\b|"
    r"cyber|(?:information|application|network|cloud|it) security|security (?:engineer|architect)|"
    r"platform engineer|infrastructure engineer|network engineer|\bsdet\b|test automation|"
    r"automation test|\bqa\b|solutions? architect|technical architect|database|\bdba\b|"
    r"python|\bjava\b|javascript|typescript|\breact\b|\.net\b|\bc#|\bphp\b|golang",
    re.I,
)
NOT_SOFTWARE = re.compile(
    r"business developer|property|land developer|\bplc\b|mechanical|electrical|civil|"
    r"teacher|tutor|lecturer|trainer|coach|assessor",
    re.I,
)
# Paid training courses advertised as jobs ("Trainee AI Engineer, no experience needed ...
# self-funded programme, fees apply"). On 25 Dec 2026 they were half of all UK tech
# salaries, posted up to 140 times each. The salary is a promise, not a job's pay.
COURSE_TITLE = re.compile(r"trainee|no experience|training course|career change", re.I)
COURSE_TEXT = re.compile(
    r"no (?:prior |previous |any )?experience (?:is )?(?:needed|required|necessary)|"
    r"not need any (?:previous |prior )?experience|traineeship|career chang|career switch|"
    r"self-funded|fees apply|course fees|funded course|at your own pace|job guarantee",
    re.I,
)
COURSE_SELLERS = re.compile(r"career switch|itol recruit|\btraining\b|online learning", re.I)


def api_key() -> str | None:
    return os.environ.get("REED_API_KEY") or dotenv_values(REPO_ROOT / ".env").get("REED_API_KEY")


def fetch_board(client: httpx.Client, search: str) -> dict | None:
    """Every page of one search, up to MAX_PAGES."""
    jobs: list[dict] = []
    total = 0
    for page in range(MAX_PAGES):
        if page:
            time.sleep(1)
        resp = client.get(
            SEARCH_URL,
            params={
                "keywords": search.replace("-", " "),
                "permanent": "true",
                "fullTime": "true",
                "resultsToTake": PAGE,
                "resultsToSkip": page * PAGE,
            },
            auth=(api_key() or "", ""),
        )
        resp.raise_for_status()
        payload = resp.json()
        found = payload.get("results") or []
        total = payload.get("totalResults") or total
        jobs.extend(found)
        if len(found) < PAGE:
            break
    return {"search": search, "total": total, "jobs": jobs}


def is_course_ad(job: dict) -> bool:
    return bool(
        COURSE_TITLE.search(job["jobTitle"])
        or COURSE_TEXT.search(job.get("jobDescription") or "")
        or COURSE_SELLERS.search(job.get("employerName") or "")
    )


def is_software_title(title: str) -> bool:
    return bool(
        SOFTWARE.search(title)
        and not NOT_SOFTWARE.search(title)
        and is_tech_title(f"{title} software")  # same business-role exclusions as elsewhere
    )


def _salary(job: dict) -> dict:
    low, high = job.get("minimumSalary"), job.get("maximumSalary")
    low, high = low or high, high or low  # some ads give only one end
    if not low or not high or (job.get("currency") or "GBP") != "GBP":
        return {}
    # Placeholders and typos: "1 - 60,000", "35 - 45", "40,000 - 400,000".
    if not MIN_YEARLY <= low <= high <= MAX_YEARLY or high > 3 * low:
        return {}
    return {
        "salary_min": low,
        "salary_max": high,
        "salary_currency": "GBP",
        "salary_period": "year",
        "salary_source": "posting",
    }


def _date(value: str | None) -> datetime | None:
    return datetime.strptime(value, "%d/%m/%Y").replace(tzinfo=UTC) if value else None


def to_posting(job: dict) -> Posting:
    title = job["jobTitle"].strip()
    course = is_course_ad(job)
    return Posting(
        source=NAME,
        source_id=str(job["jobId"]),
        raw_title=title,
        department=None,
        raw_location=job.get("locationName"),
        url=job.get("jobUrl"),
        description_text=html_to_text(job.get("jobDescription")),  # a short extract
        first_published_at=_date(job.get("date")),
        source_updated_at=None,
        is_tech=is_software_title(title) and not course,
        is_course_ad=course and is_software_title(title),
        **_salary(job),
    )


def to_places(job: dict) -> list[Place]:
    """Reed gives a town or county ("Leeds", "Surrey"). It is a UK site, so anything we
    don't recognise is a UK place."""
    raw = (job.get("locationName") or "").strip()
    known = [p for p in resolve_location(raw) if p.country_code]
    return known or [Place(raw, raw or None, "GB", "remote" in job["jobTitle"].lower())]


def employer_of(job: dict) -> tuple[str, str]:
    name = (job.get("employerName") or "Unknown employer").strip()
    return str(job.get("employerId") or name.lower()), name


SOURCE = Source(
    name=NAME,
    fetch_board=fetch_board,
    to_posting=to_posting,
    to_places=to_places,
    company_name=lambda payload, slug: slug,
    employer_of=employer_of,
    full_text=False,
    ready=lambda: bool(api_key()),
)
