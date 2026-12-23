"""Greenhouse adapter: download a company's public job board.

Run on its own from the repo root:  python -m pipelines.greenhouse.fetch
(Normally `python -m pipelines.run fetch` runs every source.)
"""

from __future__ import annotations

import httpx

BOARD_URL = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"


def fetch_board(client: httpx.Client, slug: str) -> dict | None:
    """Return the board JSON ({"jobs": [...]}), or None if the company isn't on Greenhouse."""
    resp = client.get(BOARD_URL.format(slug=slug), params={"content": "true"})
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


if __name__ == "__main__":
    from pipelines.common.fetch import run_fetch
    from pipelines.greenhouse.transform import SOURCE

    raise SystemExit(run_fetch(SOURCE))
