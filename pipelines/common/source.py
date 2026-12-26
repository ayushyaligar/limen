"""What an adapter must provide, so the shared fetch and load code can run it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import httpx

from pipelines.common.model import Place, Posting
from pipelines.common.pay import PayBox


@dataclass(frozen=True)
class Source:
    # Used as job_postings.source, companies.ats and the raw folder name.
    name: str
    # Download one company's board. Return {"jobs": [...], ...} exactly as
    # received (wrapped in a dict if the API returns a bare list), or None if
    # the company has no board on this platform.
    fetch_board: Callable[[httpx.Client, str], dict | None]
    # Translate one raw job.
    to_posting: Callable[[dict], Posting]
    to_places: Callable[[dict], list[Place]]
    # Display name for the company, from the payload if it has one.
    company_name: Callable[[dict, str], str]
    # Pay ranges the platform marks up inside the description (Greenhouse only).
    pay_boxes: Callable[[dict], list[PayBox]] = lambda job: []
    # Job sites that mix employers (Reed): one job -> (employer id, name). None means
    # each board belongs to one company.
    employer_of: Callable[[dict], tuple[str, str]] | None = None
    # False = only a short extract of each ad (Reed), so its skills can't be compared
    # with full descriptions and are not read.
    full_text: bool = True
    # False = not set up on this machine (e.g. no API key), so skip it.
    ready: Callable[[], bool] = lambda: True


def title_from_slug(slug: str) -> str:
    """'safety-culture' -> 'Safety Culture'. For platforms that don't send a name."""
    return " ".join(part.capitalize() for part in slug.replace("_", "-").split("-"))
