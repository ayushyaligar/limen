"""Pay estimates per country, or an honest "not enough data"."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.countries import V1_COUNTRIES, country_name
from app.db import pool

router = APIRouter(prefix="/salaries", tags=["salaries"])

# Below this many real salaries for the same role and level, the estimate leans on
# other roles and levels. The app should say so.
THIN = 10

ESTIMATES_SQL = """
SELECT scope, role, level, p25_ppp::int, p50_ppp::int, p75_ppp::int,
       p25_local::int8, p50_local::int8, p75_local::int8,
       currency, similar_jobs, country_jobs, companies, computed_at
FROM salary_predictions
WHERE country_code = %s
ORDER BY scope DESC, role, p50_ppp
"""

# How many real salaries we hold, for countries we can't model yet.
KNOWN_SQL = """
SELECT count(DISTINCT (jp.company_id, jp.raw_title, p.mid))
FROM posting_annual_pay p
JOIN job_postings jp ON jp.id = p.posting_id
WHERE jp.is_tech AND p.country_code = %s
"""


class Range(BaseModel):
    p25: int
    p50: int
    p75: int


class Estimate(BaseModel):
    scope: Literal["tracked", "market"]  # tracked tech companies | the whole job market
    role: str
    level: str
    ppp_usd: Range
    local: Range
    similar_jobs: int
    thin: bool


class Group(BaseModel):
    scope: Literal["tracked", "market"]
    jobs: int
    companies: int


class CountrySalaries(BaseModel):
    code: str
    name: str
    status: Literal["ok", "not_enough_data"]
    known_salaries: int
    currency: str | None
    computed_at: datetime | None
    based_on: list[Group]
    estimates: list[Estimate]


class SalaryData(BaseModel):
    """Raw query results. A dependency, so tests can swap in fake data."""

    known: int
    rows: list[tuple[str, str, str, int, int, int, int, int, int, str, int, int, int, datetime]]


def load_salary_data(code: str) -> SalaryData:
    with pool.connection() as conn:
        known = conn.execute(KNOWN_SQL, (code.upper(),)).fetchone()[0]
        rows = conn.execute(ESTIMATES_SQL, (code.upper(),)).fetchall()
    return SalaryData(known=known, rows=rows)


@router.get("/{code}", response_model=CountrySalaries)
def country_salaries(
    code: str, data: Annotated[SalaryData, Depends(load_salary_data)]
) -> CountrySalaries:
    code = code.upper()
    if code not in V1_COUNTRIES:
        raise HTTPException(404, "Not one of the launch countries")
    groups = {r[0]: Group(scope=r[0], jobs=r[11], companies=r[12]) for r in data.rows}
    return CountrySalaries(
        code=code,
        name=country_name(code),
        status="ok" if data.rows else "not_enough_data",
        known_salaries=data.known,
        currency=data.rows[0][9] if data.rows else None,
        computed_at=data.rows[0][13] if data.rows else None,
        based_on=list(groups.values()),
        estimates=[
            Estimate(
                scope=r[0],
                role=r[1],
                level=r[2],
                ppp_usd=Range(p25=r[3], p50=r[4], p75=r[5]),
                local=Range(p25=r[6], p50=r[7], p75=r[8]),
                similar_jobs=r[10],
                thin=r[10] < THIN,
            )
            for r in data.rows
        ],
    )
