"""Load the latest (or a given day's) Greenhouse snapshot.

Run from the repo root:  python -m pipelines.greenhouse.load [YYYY-MM-DD]
(Normally `python -m pipelines.run load` runs every source.)
"""

from __future__ import annotations

import sys

import psycopg

from pipelines.common.db import database_url
from pipelines.common.load import run_load
from pipelines.greenhouse.transform import SOURCE

if __name__ == "__main__":
    with psycopg.connect(database_url(), autocommit=True) as conn:
        run_load(conn, SOURCE, sys.argv[1] if len(sys.argv) > 1 else None)
