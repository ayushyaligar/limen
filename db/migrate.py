"""Apply pending SQL migrations, in filename order.

Each file in db/migrations runs exactly once, inside its own transaction,
and is recorded in schema_migrations. If a file fails, its transaction rolls
back, nothing after it runs, and re-running retries from that file.

Run from the repo root (venv active, database up):  python db/migrate.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg
from dotenv import dotenv_values

REPO_ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = Path(__file__).with_name("migrations")

BOOTSTRAP = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version    TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""


def database_url() -> str:
    url = os.environ.get("DATABASE_URL") or dotenv_values(REPO_ROOT / ".env").get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is not set (environment or repo-root .env)")
    return url


def pending_migrations(files: list[Path], applied: set[str]) -> list[Path]:
    """Files not yet applied, sorted by name (0001_..., 0002_..., ...)."""
    return sorted((f for f in files if f.stem not in applied), key=lambda f: f.name)


def main() -> int:
    files = list(MIGRATIONS_DIR.glob("*.sql"))
    with psycopg.connect(database_url(), autocommit=True) as conn:
        conn.execute(BOOTSTRAP)
        applied = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
        todo = pending_migrations(files, applied)
        if not todo:
            print("Up to date.")
            return 0
        for f in todo:
            print(f"apply {f.name} ...", end=" ", flush=True)
            with conn.transaction():
                conn.execute(f.read_text(encoding="utf-8"))
                conn.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s) ON CONFLICT DO NOTHING",
                    (f.stem,),
                )
            print("ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
