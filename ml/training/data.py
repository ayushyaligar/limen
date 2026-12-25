"""The salary dataset: one row per tech posting and country, from posting_annual_pay.

Two groups that must not be mixed, because they answer different questions:
    tracked  the tech companies we follow (Databricks, Stripe, Monzo...)
    market   everyone who advertises on a national job site (Reed, UK)
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import psycopg

SCOPES = ("tracked", "market")
# A country is modelled only with this much evidence; below it we say "not enough data".
MIN_JOBS, MIN_COMPANIES = 100, 10

# An ad reposted for ten towns is one salary, not ten: same company, country, title and pay
# count once.
QUERY = """
SELECT DISTINCT c.board_slug, p.country_code, jp.raw_title, p.mid_ppp::float8
FROM posting_annual_pay p
JOIN job_postings jp ON jp.id = p.posting_id
JOIN companies c ON c.id = jp.company_id
WHERE jp.is_tech AND p.mid_ppp IS NOT NULL AND (jp.source = 'reed') = %s
ORDER BY 1, 2, 3, 4
"""


@dataclass(frozen=True)
class Salaries:
    company: np.ndarray
    country: np.ndarray
    title: np.ndarray
    pay: np.ndarray  # annual PPP dollars, middle of the range: what we predict

    def __len__(self) -> int:
        return len(self.pay)

    def take(self, rows: np.ndarray) -> Salaries:
        return Salaries(
            self.company[rows], self.country[rows], self.title[rows], self.pay[rows]
        )  # fmt: skip


def with_enough_data(data: Salaries) -> Salaries:
    """Only the countries we have enough jobs and companies for."""
    keep = [
        c
        for c in np.unique(data.country)
        if (data.country == c).sum() >= MIN_JOBS
        and len(np.unique(data.company[data.country == c])) >= MIN_COMPANIES
    ]
    return data.take(np.isin(data.country, keep))


def load_salaries(conn: psycopg.Connection, scope: str) -> Salaries:
    """Modelled countries only; may be empty."""
    rows = conn.execute(QUERY, (scope == "market",)).fetchall()
    columns = zip(*rows, strict=True) if rows else ([], [], [], [])
    company, country, title, pay = columns
    return with_enough_data(
        Salaries(
            np.array(company, dtype=str),
            np.array(country, dtype=str),
            np.array(title, dtype=str),
            np.array(pay, dtype=float),
        )
    )
