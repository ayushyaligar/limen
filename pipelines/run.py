"""Run the pipeline for every source (or the ones you name).

From the repo root:
    python -m pipelines.run fetch                 # all sources
    python -m pipelines.run load                  # every snapshot not loaded yet
    python -m pipelines.run fetch lever ashby     # only these
    python -m pipelines.run load --date 2026-12-22

Exit codes: 0 ok, 1 some boards failed to fetch (the rest were saved).
"""

from __future__ import annotations

import argparse

import psycopg

from pipelines.ashby.adapter import SOURCE as ASHBY
from pipelines.common.db import database_url
from pipelines.common.fetch import run_fetch
from pipelines.common.load import run_load
from pipelines.greenhouse.transform import SOURCE as GREENHOUSE
from pipelines.lever.adapter import SOURCE as LEVER
from pipelines.reed.adapter import SOURCE as REED

SOURCES = {s.name: s for s in (GREENHOUSE, LEVER, ASHBY, REED)}


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m pipelines.run")
    parser.add_argument("stage", choices=["fetch", "load"])
    parser.add_argument("sources", nargs="*", metavar="source", help=", ".join(SOURCES))
    parser.add_argument("--date", help="load this day's snapshot (YYYY-MM-DD) only")
    args = parser.parse_args()
    unknown = [name for name in args.sources if name not in SOURCES]
    if unknown:
        parser.error(f"unknown source(s): {', '.join(unknown)}; choose from {', '.join(SOURCES)}")
    chosen = [SOURCES[name] for name in args.sources] or list(SOURCES.values())

    if args.stage == "fetch":
        for s in chosen:
            if not s.ready():
                print(f"[{s.name}] skipped: not set up (see pipelines/{s.name}/adapter.py)")
        return max((run_fetch(s) for s in chosen if s.ready()), default=0)

    with psycopg.connect(database_url(), autocommit=True) as conn:
        total = tech = 0
        for s in chosen:
            n, t = run_load(conn, s, args.date)
            total, tech = total + n, tech + t
        active = conn.execute("SELECT count(*) FROM job_postings WHERE is_active").fetchone()[0]
    print(f"\nAll sources: {total} jobs ({tech} tech) loaded; {active} active in DB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
