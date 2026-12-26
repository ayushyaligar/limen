"""What a student should know before choosing a country, counted from real job ads.

Every note is a count from our own data. Immigration rules are not here on purpose:
those need official sources with dates (Phase 5).
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.countries import V1_COUNTRIES, country_name
from app.db import pool

router = APIRouter(prefix="/countries", tags=["countries"])

FACTS_SQL = """
WITH here AS (          -- this country's openings at the companies we track
    SELECT DISTINCT jp.id, jp.company_id, jp.is_entry_level, jp.is_restricted,
           CASE WHEN jp.visa = 'yes' AND coalesce(jp.visa_country, %(code)s) <> %(code)s
                THEN 'no' ELSE jp.visa END AS visa
    FROM job_postings jp
    JOIN posting_locations pl ON pl.posting_id = jp.id
    WHERE jp.is_tech AND jp.is_active AND jp.source <> 'reed' AND pl.country_code = %(code)s
),
biggest AS (
    SELECT c.name, count(*) AS jobs
    FROM here JOIN companies c ON c.id = here.company_id
    GROUP BY c.id, c.name ORDER BY jobs DESC, c.name LIMIT 1
),
site AS (               -- the national job site, where we have one (UK only)
    SELECT count(*) FILTER (WHERE jp.is_course_ad) AS courses,
           count(*) FILTER (WHERE jp.is_course_ad OR jp.is_tech) AS ads
    FROM job_postings jp
    WHERE jp.source = 'reed' AND jp.is_active AND %(code)s = 'GB'
)
SELECT count(*) AS openings,
       count(*) FILTER (WHERE is_entry_level) AS entry_level,
       count(*) FILTER (WHERE visa = 'yes') AS visa_yes,
       count(*) FILTER (WHERE visa = 'no') AS visa_no,
       count(*) FILTER (WHERE is_restricted) AS restricted,
       (SELECT name FROM biggest), coalesce((SELECT jobs FROM biggest), 0),
       (SELECT courses FROM site), (SELECT ads FROM site),
       (SELECT count(*) FROM companies WHERE ats <> 'reed'),
       (SELECT min(scope) FROM salary_predictions WHERE country_code = %(code)s)
FROM here
"""


class Facts(BaseModel):
    openings: int
    entry_level: int
    visa_yes: int
    visa_no: int
    restricted: int
    biggest_company: str | None
    biggest_jobs: int
    course_ads: int
    site_ads: int
    tracked_companies: int
    pay_scope: Literal["tracked", "market"] | None


class Note(BaseModel):
    kind: Literal["courses", "entry_level", "visa", "restricted", "one_company", "pay", "sample"]
    title: str
    detail: str


class CountryNotes(BaseModel):
    code: str
    name: str
    notes: list[Note]


def load_facts(code: str) -> Facts:
    with pool.connection() as conn:
        row = conn.execute(FACTS_SQL, {"code": code.upper()}).fetchone()
    return Facts(**dict(zip(Facts.model_fields, row, strict=True)))


def _say(count: int, none: str, what: str) -> str:
    """'None say they won’t' | '1 says it won’t' | '52 say they won’t'"""
    if count == 0:
        return f"{none} say they {what}"
    return f"1 says it {what}" if count == 1 else f"{count:,} say they {what}"


def build_notes(f: Facts) -> list[Note]:
    """The most important first."""
    notes: list[Note] = []

    def add(kind: str, title: str, detail: str) -> None:
        notes.append(Note(kind=kind, title=title, detail=detail))

    if f.site_ads and f.course_ads / f.site_ads >= 0.05:
        add(
            "courses",
            "Watch out for courses posing as jobs",
            f"{f.course_ads:,} of the {f.site_ads:,} UK tech ads we found on the job site Reed "
            "were for training courses, often titled “Trainee”. "
            "If you have to pay, it isn’t a job.",
        )
    if f.openings:
        if f.entry_level == 0:
            add(
                "entry_level",
                "No first jobs right now",
                f"None of the {f.openings:,} openings here are for interns, new "
                "graduates or people with up to a year of experience.",
            )
        elif f.entry_level / f.openings < 0.10:
            add(
                "entry_level",
                "Very few first jobs",
                f"Only {f.entry_level:,} of the {f.openings:,} openings here "
                + ("is" if f.entry_level == 1 else "are")
                + " for interns, new graduates or people with up to a year of experience.",
            )
        silent = f.openings - f.visa_yes - f.visa_no
        if f.visa_yes == f.visa_no == 0:
            detail = "None of the ads say whether they sponsor a visa. Ask before you apply."
        else:
            yes = _say(f.visa_yes, "None", "can sponsor a visa")
            no = _say(f.visa_no, "none", "won’t")
            detail = f"{yes}, {no}, and {silent:,} don’t mention it. Ask before you apply."
        if silent / f.openings > 0.5:
            add("visa", "Most ads don’t mention visas", detail)
        else:
            add("visa", "Check each ad for visa sponsorship", detail)
        if f.restricted / f.openings >= 0.03:
            add(
                "restricted",
                "Some jobs need citizenship or security clearance",
                f"{f.restricted:,} of the {f.openings:,} openings ask for one or the other, and "
                "are rarely open to international students.",
            )
        if f.biggest_company and f.biggest_jobs / f.openings >= 0.25:
            add(
                "one_company",
                "One company makes up much of this",
                f"{f.biggest_company} has {f.biggest_jobs:,} of the {f.openings:,} openings. If it "
                "slows down hiring, this number falls.",
            )
    if f.pay_scope == "tracked":
        add(
            "pay",
            "Pay is from top tech companies",
            "Don’t compare it with the UK’s, which covers all kinds of employers.",
        )
    elif f.pay_scope == "market":
        add(
            "pay",
            "Pay covers all kinds of employers",
            "Don’t compare it with the US or Canada, where it comes from top tech companies only.",
        )
    add(
        "sample",
        "This is a sample, not every job",
        f"Openings come from the {f.tracked_companies} tech companies we track.",
    )
    return notes


@router.get("/{code}/notes", response_model=CountryNotes)
def country_notes(code: str, facts: Annotated[Facts, Depends(load_facts)]) -> CountryNotes:
    code = code.upper()
    if code not in V1_COUNTRIES:
        raise HTTPException(404, "Not one of the launch countries")
    return CountryNotes(code=code, name=country_name(code), notes=build_notes(facts))
