"""Apply pending SQL migrations, in filename order.

Each file in db/migrations runs exactly once, inside its own transaction,
and is recorded in schema_migrations. If a file fails, its transaction rolls
back, nothing after it runs, and re-running retries from that file.

Never edit a migration that has run: databases that already have it would silently miss
the change. Add a new file instead. Each file's checksum is stored when it runs, and an
edited one stops the script.

Run from the repo root (venv active, database up):  python db/migrate.py
"""

from __future__ import annotations

import hashlib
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
);
ALTER TABLE schema_migrations ADD COLUMN IF NOT EXISTS checksum TEXT;
"""


def database_url() -> str:
    url = os.environ.get("DATABASE_URL") or dotenv_values(REPO_ROOT / ".env").get("DATABASE_URL")
    if not url:
        sys.exit("DATABASE_URL is not set (environment or repo-root .env)")
    return url


def pending_migrations(files: list[Path], applied: set[str]) -> list[Path]:
    """Files not yet applied, sorted by name (0001_..., 0002_..., ...)."""
    return sorted((f for f in files if f.stem not in applied), key=lambda f: f.name)


def checksum(sql: str) -> str:
    return hashlib.sha256(sql.encode()).hexdigest()


def edited_migrations(files: dict[str, str], applied: dict[str, str | None]) -> list[str]:
    """Names of migrations whose SQL changed after they ran. No stored checksum (they ran
    before checksums existed) = can't tell."""
    return sorted(
        name
        for name, sql in files.items()
        if applied.get(name) is not None and applied[name] != checksum(sql)
    )


def main() -> int:
    files = list(MIGRATIONS_DIR.glob("*.sql"))
    with psycopg.connect(database_url(), autocommit=True) as conn:
        conn.execute(BOOTSTRAP)
        applied = dict(conn.execute("SELECT version, checksum FROM schema_migrations").fetchall())
        # read_text turns Windows line endings into plain ones, so they never count as an edit.
        sql = {f.stem: f.read_text(encoding="utf-8") for f in files}
        if edited := edited_migrations(sql, applied):
            print(
                f"Edited after it ran here: {', '.join(edited)}.\n"
                "Undo that edit and put the change in a new migration file."
            )
            return 1
        for name in applied.keys() & sql.keys():
            conn.execute(
                "UPDATE schema_migrations SET checksum = %s"
                " WHERE version = %s AND checksum IS NULL",
                (checksum(sql[name]), name),
            )
        todo = pending_migrations(files, set(applied))
        if not todo:
            print("Up to date.")
            return 0
        for f in todo:
            print(f"apply {f.name} ...", end=" ", flush=True)
            with conn.transaction():
                conn.execute(sql[f.stem])
                conn.execute(
                    "INSERT INTO schema_migrations (version, checksum) VALUES (%s, %s)",
                    (f.stem, checksum(sql[f.stem])),
                )
            print("ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
