"""Country-level job summaries: what the World Puzzle map colours by."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from app.countries import V1_COUNTRIES, country_name
from app.db import pool

router = APIRouter(prefix="/countries", tags=["countries"])

# Two ways to count, answering two different questions:
#   tech_jobs  "how many openings could I apply to from this country?"
#              Each posting counts once per country it lists.
#   demand     "how much hiring is happening here?"  A posting listed in
#              n countries counts 1/n in each, so one remote job open in 15
#              European countries doesn't look like 15 jobs. Sums to the real
#              number of postings across all countries.
# Reed is left out: it lists the whole UK market, not the companies we track, and
# would make the UK look like the world's tech capital. It is used for salaries.
COUNTRY_STATS_SQL = """
WITH posting_country AS (       -- one row per (posting, country)
    SELECT pl.posting_id, pl.country_code, bool_or(pl.is_remote) AS is_remote
    FROM posting_locations pl
    JOIN job_postings jp ON jp.id = pl.posting_id
    WHERE jp.is_tech AND jp.is_active AND jp.source <> 'reed' AND pl.country_code IS NOT NULL
    GROUP BY pl.posting_id, pl.country_code
),
weight AS (                     -- 1 / number of countries the posting lists
    SELECT posting_id, 1.0 / count(*) AS w
    FROM posting_country
    GROUP BY posting_id
)
SELECT
    pc.country_code,
    count(*)                                                        AS tech_jobs,
    round(sum(weight.w), 1)::float                                  AS demand,
    count(DISTINCT jp.company_id)                                   AS hiring_companies,
    count(*) FILTER (WHERE pc.is_remote)                            AS remote_jobs,
    count(*) FILTER (
        WHERE jp.first_published_at >= now() - interval '30 days')  AS posted_last_30d
FROM posting_country pc
JOIN weight USING (posting_id)
JOIN job_postings jp ON jp.id = pc.posting_id
GROUP BY pc.country_code
ORDER BY demand DESC
"""

META_SQL = "SELECT max(last_fetched_at), count(*) FROM companies WHERE ats <> 'reed'"


class CountryStats(BaseModel):
    code: str
    name: str
    in_v1: bool
    tech_jobs: int
    demand: float
    hiring_companies: int
    remote_jobs: int
    posted_last_30d: int


class CountrySummary(BaseModel):
    snapshot_at: datetime | None
    tracked_companies: int
    scope: Literal["v1", "all"]
    countries: list[CountryStats]


class SummaryData(BaseModel):
    """Raw query results. A dependency, so tests can swap in fake data."""

    snapshot_at: datetime | None
    tracked_companies: int
    rows: list[tuple[str, int, float, int, int, int]]


def load_summary_data() -> SummaryData:
    with pool.connection() as conn:
        snapshot_at, tracked = conn.execute(META_SQL).fetchone()
        rows = conn.execute(COUNTRY_STATS_SQL).fetchall()
    return SummaryData(snapshot_at=snapshot_at, tracked_companies=tracked, rows=rows)


@router.get("/summary", response_model=CountrySummary)
def summary(
    data: Annotated[SummaryData, Depends(load_summary_data)],
    scope: Annotated[Literal["v1", "all"], Query(description="v1 = the 8 launch countries")] = "v1",
) -> CountrySummary:
    countries = [
        CountryStats(
            code=code,
            name=country_name(code),
            in_v1=code in V1_COUNTRIES,
            tech_jobs=jobs,
            demand=demand,
            hiring_companies=companies,
            remote_jobs=remote,
            posted_last_30d=recent,
        )
        for code, jobs, demand, companies, remote, recent in data.rows
        if scope == "all" or code in V1_COUNTRIES
    ]
    if scope == "v1":
        # Every v1 country appears, even with zero jobs, so the map has no holes.
        seen = {c.code for c in countries}
        countries += [
            CountryStats(
                code=code,
                name=name,
                in_v1=True,
                tech_jobs=0,
                demand=0.0,
                hiring_companies=0,
                remote_jobs=0,
                posted_last_30d=0,
            )
            for code, name in V1_COUNTRIES.items()
            if code not in seen
        ]
    return CountrySummary(
        snapshot_at=data.snapshot_at,
        tracked_companies=data.tracked_companies,
        scope=scope,
        countries=countries,
    )
