"""Stage 2b: load one day's raw Greenhouse snapshot into Postgres.

Re-runnable: loading the same day twice gives the same database. The
snapshot time comes from the fetch manifest, not from "now", so results
don't depend on when you happen to run the loader.

Run from the repo root:  python -m pipelines.greenhouse.load [YYYY-MM-DD]
(no date = latest snapshot on disk)
"""

from __future__ import annotations

import gzip
import json
import sys
from datetime import datetime
from pathlib import Path

import psycopg

from pipelines.common.db import database_url
from pipelines.greenhouse.fetch import RAW_DIR
from pipelines.greenhouse.transform import to_places, to_posting

UPSERT_COMPANY = """
INSERT INTO companies (name, ats, board_slug, last_fetched_at)
VALUES (%(name)s, 'greenhouse', %(slug)s, %(ts)s)
ON CONFLICT (ats, board_slug) DO UPDATE SET
    name = EXCLUDED.name,
    last_fetched_at = GREATEST(companies.last_fetched_at, EXCLUDED.last_fetched_at)
RETURNING id
"""

UPSERT_POSTING = """
INSERT INTO job_postings (
    source, source_id, company_id, raw_title, department, raw_location, url,
    description_text, first_published_at, source_updated_at, is_tech,
    first_seen_at, last_seen_at
) VALUES (
    %(source)s, %(source_id)s, %(company_id)s, %(raw_title)s, %(department)s,
    %(raw_location)s, %(url)s, %(description_text)s, %(first_published_at)s,
    %(source_updated_at)s, %(is_tech)s, %(ts)s, %(ts)s
)
ON CONFLICT (source, source_id) DO UPDATE SET
    company_id = EXCLUDED.company_id,
    raw_title = EXCLUDED.raw_title,
    department = EXCLUDED.department,
    raw_location = EXCLUDED.raw_location,
    url = EXCLUDED.url,
    description_text = EXCLUDED.description_text,
    first_published_at = EXCLUDED.first_published_at,
    source_updated_at = EXCLUDED.source_updated_at,
    is_tech = EXCLUDED.is_tech,
    first_seen_at = LEAST(job_postings.first_seen_at, EXCLUDED.first_seen_at),
    last_seen_at = GREATEST(job_postings.last_seen_at, EXCLUDED.last_seen_at)
RETURNING id
"""

# Active = seen in the company's most recent snapshot.
REFRESH_ACTIVE = """
UPDATE job_postings jp
SET is_active = (jp.last_seen_at >= c.last_fetched_at)
FROM companies c
WHERE jp.company_id = c.id AND c.id = %(company_id)s
"""


def snapshot_dir(date: str | None) -> Path:
    if date:
        return RAW_DIR / date
    days = sorted(p for p in RAW_DIR.iterdir() if (p / "_manifest.json").exists())
    if not days:
        sys.exit(f"No snapshots in {RAW_DIR}")
    return days[-1]


def load_company(conn: psycopg.Connection, path: Path, ts: datetime) -> tuple[int, int]:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        jobs = json.load(fh).get("jobs", [])
    slug = path.name.removesuffix(".json.gz")
    name = jobs[0].get("company_name", slug) if jobs else slug

    with conn.transaction():
        company_id = conn.execute(
            UPSERT_COMPANY, {"name": name, "slug": slug, "ts": ts}
        ).fetchone()[0]
        tech = 0
        for job in jobs:
            posting = to_posting(job)
            tech += posting.is_tech
            params = {**posting.__dict__, "company_id": company_id, "ts": ts}
            posting_id = conn.execute(UPSERT_POSTING, params).fetchone()[0]
            # Locations are fully derived from the raw string: replace, don't merge.
            conn.execute("DELETE FROM posting_locations WHERE posting_id = %s", (posting_id,))
            conn.cursor().executemany(
                "INSERT INTO posting_locations"
                " (posting_id, position, raw_part, city, country_code, is_remote)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (posting_id, i, p.raw_part, p.city, p.country_code, p.is_remote)
                    for i, p in enumerate(to_places(job))
                ],
            )
        conn.execute(REFRESH_ACTIVE, {"company_id": company_id})
    return len(jobs), tech


def main() -> int:
    day = snapshot_dir(sys.argv[1] if len(sys.argv) > 1 else None)
    manifest = json.loads((day / "_manifest.json").read_text(encoding="utf-8"))
    ts = datetime.fromisoformat(manifest["started_at"])
    # Only boards that fetched successfully; a failed fetch must not mark jobs inactive.
    slugs = sorted(manifest["ok"])

    with psycopg.connect(database_url(), autocommit=True) as conn:
        total = total_tech = 0
        for slug in slugs:
            n, tech = load_company(conn, day / f"{slug}.json.gz", ts)
            total, total_tech = total + n, total_tech + tech
            print(f"{slug:<12} {n:>5} jobs  {tech:>5} tech")
        active = conn.execute("SELECT count(*) FROM job_postings WHERE is_active").fetchone()[0]
    print(f"\nLoaded {day.name}: {total} jobs ({total_tech} tech); {active} active in DB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
