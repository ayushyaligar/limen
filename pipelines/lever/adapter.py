"""Lever adapter: public postings API (no key).

    GET https://api.lever.co/v0/postings/<slug>?mode=json&skip=0&limit=100

Lever runs a separate EU instance (api.eu.lever.co) for companies whose data
lives in Europe; a slug that 404s on the global host is retried there.
Responses are a bare JSON list, so we save {"host": ..., "jobs": [...]}.

Useful fields: `country` (ISO code, set by the company), `categories`
(location, allLocations, team, department, commitment), `workplaceType`,
`createdAt` (milliseconds since 1970), and an optional `salaryRange`
{min, max, currency, interval}.
"""

from __future__ import annotations

from datetime import UTC, datetime

import httpx

from pipelines.common.geo import Place, country_code, resolve_location
from pipelines.common.model import Posting, salary_period
from pipelines.common.roles import is_tech_title
from pipelines.common.source import Source, title_from_slug
from pipelines.common.text import html_to_text

NAME = "lever"
HOSTS = ("https://api.lever.co", "https://api.eu.lever.co")
PAGE = 100


def _fetch_host(client: httpx.Client, host: str, slug: str) -> list[dict] | None:
    """All postings from one host, page by page; None if the host doesn't know the slug."""
    url = f"{host}/v0/postings/{slug}"
    jobs: list[dict] = []
    skip = 0
    while True:
        resp = client.get(url, params={"mode": "json", "skip": skip, "limit": PAGE})
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        page = resp.json()
        jobs.extend(page)
        if len(page) < PAGE:
            return jobs
        skip += PAGE


def fetch_board(client: httpx.Client, slug: str) -> dict | None:
    """Try the global host, then the EU one. Some EU companies (Spotify) answer on
    the global host with an empty list, so "empty" also moves on to the EU host."""
    first_empty: str | None = None
    for host in HOSTS:
        jobs = _fetch_host(client, host, slug)
        if jobs:
            return {"host": host, "jobs": jobs}
        if jobs is not None and first_empty is None:
            first_empty = host
    return {"host": first_empty, "jobs": []} if first_empty else None


def _description(job: dict) -> str:
    """Lever splits a posting into intro, bulleted lists and a closing section."""
    parts = [job.get("descriptionPlain") or ""]
    for block in job.get("lists") or []:
        parts.append(block.get("text") or "")
        parts.append(html_to_text(block.get("content")))
    parts.append(job.get("additionalPlain") or "")
    return "\n\n".join(p.strip() for p in parts if p and p.strip())


def to_posting(job: dict) -> Posting:
    cats = job.get("categories") or {}
    created = job.get("createdAt")
    salary = job.get("salaryRange") or {}
    has_salary = salary.get("min") is not None or salary.get("max") is not None
    return Posting(
        source=NAME,
        source_id=str(job["id"]),
        raw_title=job["text"].strip(),
        department=cats.get("department") or cats.get("team"),
        raw_location=cats.get("location"),
        url=job.get("hostedUrl"),
        description_text=_description(job),
        first_published_at=datetime.fromtimestamp(created / 1000, UTC) if created else None,
        source_updated_at=None,
        is_tech=is_tech_title(job["text"]),
        salary_min=salary.get("min") if has_salary else None,
        salary_max=salary.get("max") if has_salary else None,
        salary_currency=(salary.get("currency") or None) if has_salary else None,
        salary_period=salary_period(salary.get("interval")) if has_salary else None,
        salary_source="posting" if has_salary else None,
    )


def to_places(job: dict) -> list[Place]:
    """Parse the location strings; the posting's own `country` fills gaps."""
    cats = job.get("categories") or {}
    remote = (job.get("workplaceType") or "").lower() == "remote"
    raws = cats.get("allLocations") or ([cats["location"]] if cats.get("location") else [])
    places: list[Place] = []
    for raw in raws:
        for p in resolve_location(raw):
            p = Place(p.raw_part, p.city, p.country_code, p.is_remote or remote)
            if p not in places:
                places.append(p)
    fallback = country_code(job.get("country"))
    if fallback and not any(p.country_code for p in places):
        # e.g. "Remote" or an office nickname: trust the company's country field.
        places = [Place(p.raw_part, p.city, fallback, p.is_remote) for p in places] or [
            Place(cats.get("location") or "", None, fallback, remote)
        ]
    return places or [Place(cats.get("location") or "", None, None, remote)]


def company_name(payload: dict, slug: str) -> str:
    return title_from_slug(slug)  # Lever's feed carries no company name


SOURCE = Source(NAME, fetch_board, to_posting, to_places, company_name)
