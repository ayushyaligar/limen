"""Download World Bank PPP factors into ppp_factors.

    python -m pipelines.ppp      # from the repo root; new figures appear about twice a year

PPP (purchasing power parity) answers "how much local money buys what $1 buys in
the US?". Dividing a salary by it gives dollars of equal buying power, which an
exchange rate does not: rates follow trade and finance, not the price of rent.
We use the household-consumption factor, since salaries are spent by households.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import httpx
import psycopg

from pipelines.common.db import database_url
from pipelines.common.fetch import HEADERS, RAW_ROOT
from pipelines.common.pay import CURRENCY_OF

INDICATOR = "PA.NUS.PRVT.PP"
URL = f"https://api.worldbank.org/v2/country/{{countries}}/indicator/{INDICATOR}"


def parse(payload: list) -> list[tuple[str, int, float]]:
    """[header, records] -> (country_code, year, factor), skipping years without a value."""
    if len(payload) < 2 or not payload[1]:
        raise ValueError(f"unexpected World Bank response: {payload}")
    if payload[0]["pages"] != 1:
        raise ValueError("response has several pages; raise per_page")
    return [
        (r["country"]["id"], int(r["date"]), float(r["value"]))
        for r in payload[1]
        if r["value"] is not None
    ]


def main() -> int:
    now = datetime.now(UTC)
    resp = httpx.get(
        URL.format(countries=";".join(sorted(CURRENCY_OF))),
        params={"format": "json", "date": f"{now.year - 5}:{now.year}", "per_page": 1000},
        headers=HEADERS,
        timeout=60,
    )
    resp.raise_for_status()
    payload = resp.json()
    out_dir = RAW_ROOT / "worldbank"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{INDICATOR}-{now:%Y-%m-%d}.json").write_text(json.dumps(payload), encoding="utf-8")

    rows = parse(payload)
    with psycopg.connect(database_url()) as conn, conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO ppp_factors (country_code, year, factor, fetched_at)"
            " VALUES (%s, %s, %s, %s) ON CONFLICT (country_code, year)"
            " DO UPDATE SET factor = EXCLUDED.factor, fetched_at = EXCLUDED.fetched_at",
            [(*row, now) for row in rows],
        )
    latest = {code: (year, factor) for code, year, factor in sorted(rows)}
    for code, (year, factor) in latest.items():
        print(f"  {code} {year}  {factor:>10.4f} {CURRENCY_OF[code]} per PPP dollar")
    if missing := sorted(set(CURRENCY_OF) - set(latest)):
        print("  no factor for:", ", ".join(missing))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
