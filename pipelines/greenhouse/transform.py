"""Greenhouse adapter: turn one raw Greenhouse job into clean records (pure, no I/O)."""

from __future__ import annotations

from datetime import datetime

from pipelines.common.geo import Place, resolve_location
from pipelines.common.model import Posting
from pipelines.common.pay import greenhouse_boxes
from pipelines.common.roles import is_tech_title
from pipelines.common.source import Source
from pipelines.common.text import html_to_text
from pipelines.greenhouse.fetch import fetch_board

NAME = "greenhouse"


def _parse_ts(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def to_posting(job: dict) -> Posting:
    departments = [d["name"] for d in job.get("departments") or [] if d.get("name")]
    return Posting(
        source=NAME,
        source_id=str(job["id"]),
        raw_title=job["title"].strip(),
        department=departments[0] if departments else None,
        raw_location=(job.get("location") or {}).get("name"),
        url=job.get("absolute_url"),
        description_text=html_to_text(job.get("content")),
        first_published_at=_parse_ts(job.get("first_published")),
        source_updated_at=_parse_ts(job.get("updated_at")),
        is_tech=is_tech_title(job["title"]),
    )


def to_places(job: dict) -> list[Place]:
    """Resolve the location string; fall back to the offices list ("Hybrid" etc.)."""
    raw = (job.get("location") or {}).get("name")
    places = resolve_location(raw)
    if not any(p.country_code for p in places):
        remote = any(p.is_remote for p in places)
        from_offices: list[Place] = []
        for office in job.get("offices") or []:
            for p in resolve_location(office.get("name")):
                p = Place(p.raw_part, p.city, p.country_code, p.is_remote or remote)
                if p.country_code and p not in from_offices:
                    from_offices.append(p)
        if from_offices:
            places = from_offices
    if not places:
        places = [Place(raw or "", None, None, False)]
    return places


def company_name(payload: dict, slug: str) -> str:
    jobs = payload.get("jobs") or []
    return jobs[0].get("company_name", slug) if jobs else slug


SOURCE = Source(
    name=NAME,
    fetch_board=fetch_board,
    to_posting=to_posting,
    to_places=to_places,
    company_name=company_name,
    pay_boxes=lambda job: greenhouse_boxes(job.get("content")),
)
