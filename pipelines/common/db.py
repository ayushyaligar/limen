"""Database connection settings shared by all pipelines."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import dotenv_values

REPO_ROOT = Path(__file__).resolve().parents[2]


def database_url() -> str:
    url = os.environ.get("DATABASE_URL") or dotenv_values(REPO_ROOT / ".env").get("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set (environment or repo-root .env)")
    return url
