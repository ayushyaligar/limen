"""Stage 2a: turn one raw Greenhouse job into clean records (pure, no I/O)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from pipelines.common.geo import Place, resolve_location
from pipelines.common.roles import is_tech_title
from pipelines.common.text import html_to_text

SOURCE = "greenhouse"


@dataclass(frozen=True)
class Posting:
    source: str
    source_id: str
    raw_title: str
    department: str | None
    raw_location: str | None
    url: str | None
    description_text: str
    first_published_at: datetime | None
    source_updated_at: datetime | None
    is_tech: bool


def _parse_ts(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def to_posting(job: dict) -> Posting:
    departments = [d["name"] for d in job.get("departments") or [] if d.get("name")]
    return Posting(
        source=SOURCE,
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
