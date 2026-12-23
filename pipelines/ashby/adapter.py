"""Ashby adapter: public job posting API (no key).

    GET https://api.ashbyhq.com/posting-api/job-board/<slug>?includeCompensation=true

One response holds the whole board (no pagination). Locations come already
split: `address.postalAddress` {addressLocality, addressRegion,
addressCountry} for the main office plus `secondaryLocations[]`, so we read
those first and only parse the free-text `location` as a fallback.
Compensation, when the company publishes it, sits in
`compensation.summaryComponents[]`; we keep the "Salary" component.
"""

from __future__ import annotations

from datetime import datetime

import httpx

from pipelines.common.geo import Place, resolve_location, structured_place
from pipelines.common.model import Posting, salary_period
from pipelines.common.roles import is_tech_title
from pipelines.common.source import Source, title_from_slug
from pipelines.common.text import html_to_text

NAME = "ashby"
BOARD_URL = "https://api.ashbyhq.com/posting-api/job-board/{slug}"


def fetch_board(client: httpx.Client, slug: str) -> dict | None:
    resp = client.get(BOARD_URL.format(slug=slug), params={"includeCompensation": "true"})
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    payload = resp.json()
    return payload if isinstance(payload, dict) and "jobs" in payload else None


def _job_id(job: dict) -> str:
    # `id` is present in practice; the job URL ends in the same id as a fallback.
    return str(job.get("id") or (job.get("jobUrl") or "").rstrip("/").rsplit("/", 1)[-1])


def _salary(job: dict) -> dict:
    comp = job.get("compensation") or {}
    for c in comp.get("summaryComponents") or []:
        if (c.get("compensationType") or "").lower() == "salary" and (
            c.get("minValue") is not None or c.get("maxValue") is not None
        ):
            return {
                "salary_min": c.get("minValue"),
                "salary_max": c.get("maxValue"),
                "salary_currency": c.get("currencyCode"),
                "salary_period": salary_period(c.get("interval")),
                "salary_source": "posting",
            }
    return {}


def to_posting(job: dict) -> Posting:
    published = job.get("publishedAt")
    return Posting(
        source=NAME,
        source_id=_job_id(job),
        raw_title=job["title"].strip(),
        department=job.get("department") or job.get("team"),
        raw_location=job.get("location"),
        url=job.get("jobUrl"),
        description_text=job.get("descriptionPlain") or html_to_text(job.get("descriptionHtml")),
        first_published_at=datetime.fromisoformat(published) if published else None,
        source_updated_at=None,
        is_tech=is_tech_title(job["title"]),
        **_salary(job),
    )


def _place(location: str | None, address: dict | None, remote: bool) -> list[Place]:
    postal = (address or {}).get("postalAddress") or address or {}
    place = structured_place(
        postal.get("addressLocality"), postal.get("addressCountry"), location or "", remote
    )
    if place:
        return [place]
    parsed = resolve_location(location)
    return [Place(p.raw_part, p.city, p.country_code, p.is_remote or remote) for p in parsed]


def to_places(job: dict) -> list[Place]:
    workplace = (job.get("workplaceType") or "").lower()
    remote = workplace == "remote" or (not workplace and bool(job.get("isRemote")))
    places: list[Place] = []
    candidates = [(job.get("location"), job.get("address"))] + [
        (s.get("location"), s.get("address")) for s in job.get("secondaryLocations") or []
    ]
    for location, address in candidates:
        for p in _place(location, address, remote):
            if p not in places:
                places.append(p)
    return places or [Place(job.get("location") or "", None, None, remote)]


def company_name(payload: dict, slug: str) -> str:
    return title_from_slug(slug)  # the posting API carries no company name


SOURCE = Source(NAME, fetch_board, to_posting, to_places, company_name)
