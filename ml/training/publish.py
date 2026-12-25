"""Train on everything and write the salary table the app reads.

    python -m ml.training.publish      # from the repo root; the daily job runs it

Model: the linear regression. On companies it has never seen it beats the tree, our
boosting and LightGBM in every country, though not always by a clear margin
(see ml.training.evaluate); more salaries may change that.
"""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np
import psycopg

from ml.scratch.linear import LinearRegression
from ml.training.data import SCOPES, Salaries, load_salaries
from ml.training.evaluate import cross_predict
from ml.training.features import fields, level
from ml.training.split import company_folds
from pipelines.common.db import database_url
from pipelines.common.pay import CURRENCY_OF

MODEL_VERSION = "linear-1"
# A level or field the model has hardly seen has no effect of its own, so "intern" would
# silently get mid-level pay. Below this many examples we publish nothing for it.
MIN_SEEN = 5

# role -> (example job title, the field it switches on)
ROLES = {
    "software": ("Software Engineer", None),
    "machine-learning": ("Machine Learning Engineer", "machine learning"),
    "data": ("Data Engineer", "data"),
    "data-analyst": ("Data Analyst", "analyst"),
    "security": ("Security Engineer", "security"),
    "infrastructure": ("Site Reliability Engineer", "infrastructure"),
    "solutions": ("Solutions Engineer", "customer-facing"),
    "testing": ("QA Engineer", "testing"),
    "support": ("Support Engineer", "support / IT"),
    "product": ("Product Manager", "product manager"),
}
LEVELS = {
    "intern": "{} Intern",
    "new grad": "New Grad {}",
    "mid": "{}",
    "senior": "Senior {}",
    "staff": "Staff {}",
}


def predictions(data: Salaries) -> list[dict]:
    """One row per modelled country, role and level we have seen, in PPP dollars."""
    model = LinearRegression().fit(data)
    # How far off is it on companies it never saw? That spread is the honest range.
    miss = np.log(data.pay / cross_predict(LinearRegression, data, company_folds(data.company)))
    levels = np.array([level(t) for t in data.title])
    kinds = [fields(t) for t in data.title]

    rows = []
    for country in np.unique(data.country):
        here = data.country == country
        spread = np.exp(np.percentile(miss[here], [25, 50, 75]))
        for role, (title, field) in ROLES.items():
            in_role = np.array([field in k if field else not k for k in kinds])
            for lvl, pattern in LEVELS.items():
                if min(in_role.sum(), (levels == lvl).sum()) < MIN_SEEN:
                    continue
                job = Salaries(
                    np.array(["?"]), np.array([country]), np.array([pattern.format(title)]),
                    np.array([1.0]),
                )  # fmt: skip
                p25, p50, p75 = model.predict(job)[0] * spread
                rows.append(
                    {
                        "country": str(country),
                        "role": role,
                        "level": lvl,
                        "p25": float(p25),
                        "p50": float(p50),
                        "p75": float(p75),
                        "similar": int((here & in_role & (levels == lvl)).sum()),
                        "jobs": int(here.sum()),
                        "companies": len(np.unique(data.company[here])),
                    }  # fmt: skip
                )
    return rows


INSERT = """
INSERT INTO salary_predictions
SELECT %(country)s, %(scope)s, %(role)s, %(level)s,
       round(%(p25)s::numeric), round(%(p50)s::numeric), round(%(p75)s::numeric),
       round(%(p25)s::numeric * f.factor), round(%(p50)s::numeric * f.factor),
       round(%(p75)s::numeric * f.factor),
       %(currency)s, %(similar)s, %(jobs)s, %(companies)s, %(version)s, %(now)s
FROM (SELECT factor FROM ppp_factors WHERE country_code = %(country)s
      ORDER BY year DESC LIMIT 1) f
"""


def main() -> int:
    now = datetime.now(UTC)
    with psycopg.connect(database_url()) as conn:
        rows = [
            {**row, "scope": scope, "currency": CURRENCY_OF[row["country"]]}
            for scope in SCOPES
            if len(data := load_salaries(conn, scope))
            for row in predictions(data)
        ]
        if not rows:
            print("No country has enough salaries; kept the old predictions.")
            return 1
        with conn.cursor() as cur:  # readers see the old table until this commits
            cur.execute("DELETE FROM salary_predictions")
            cur.executemany(INSERT, [{**r, "version": MODEL_VERSION, "now": now} for r in rows])
    for r in rows:
        if r["role"] == "software":
            print(
                f"  {r['country']} {r['scope']:<8}{r['level']:<9}"
                f"{r['p25']:>9,.0f} {r['p50']:>9,.0f} {r['p75']:>9,.0f}  PPP $"
                f"   ({r['similar']} similar jobs)"
            )
    print(f"Published {len(rows)} salary estimates")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
