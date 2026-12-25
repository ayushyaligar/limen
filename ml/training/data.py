"""The salary dataset: one row per tech posting and country, from posting_annual_pay."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import psycopg

MODELLED = ("US", "CA")  # the other countries have too few salaries (see the baseline doc)

QUERY = """
SELECT c.board_slug, p.country_code, jp.raw_title, p.mid_ppp::float8
FROM posting_annual_pay p
JOIN job_postings jp ON jp.id = p.posting_id
JOIN companies c ON c.id = jp.company_id
WHERE jp.is_tech AND p.mid_ppp IS NOT NULL AND p.country_code = ANY(%s)
ORDER BY p.posting_id, p.country_code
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


def load_salaries(conn: psycopg.Connection, countries: tuple[str, ...] = MODELLED) -> Salaries:
    rows = conn.execute(QUERY, (list(countries),)).fetchall()
    if not rows:
        raise RuntimeError("no salaries found; run pipelines.run load, then pipelines.ppp")
    company, country, title, pay = zip(*rows, strict=True)
    return Salaries(np.array(company), np.array(country), np.array(title), np.array(pay))
