"""The shape every source is translated into before it reaches the database.

Each source (Greenhouse, Lever, Ashby...) has its own raw format. Its adapter
turns one raw job into a Posting plus a list of Places; everything after
that (loading, the tech filter, the API) only ever sees these two types.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from pipelines.common.geo import Place

__all__ = ["Place", "Posting", "salary_period"]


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
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    salary_period: str | None = None  # 'year' | 'month' | 'day' | 'hour'
    salary_source: str | None = None  # where the numbers came from, e.g. 'posting'
    is_course_ad: bool = False  # a paid training course advertised as a job


def salary_period(interval: str | None) -> str | None:
    """Map a source's pay interval ('per-year-salary', '1 YEAR', ...) to our four values."""
    if not interval:
        return None
    text = interval.lower()
    for period in ("year", "month", "week", "day", "hour"):
        if period in text:
            return None if period == "week" else period  # no 'week' in the schema yet
    if "annual" in text:
        return "year"
    return None
