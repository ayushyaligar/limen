"""Stage 1 of the Greenhouse pipeline: fetch boards and save them untouched.

No cleaning happens here. If the cleaning code has a bug, we fix it and
re-run cleaning from these files without fetching anything again.

Run from the repo root:  python -m pipelines.greenhouse.fetch
"""

from __future__ import annotations

import gzip
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

BOARD_URL = "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
REPO_ROOT = Path(__file__).resolve().parents[2]
COMPANIES_FILE = Path(__file__).with_name("companies.txt")
RAW_DIR = REPO_ROOT / "data" / "raw" / "greenhouse"
DELAY_SECONDS = 1.0  # one request per second: polite, and still fast enough


def load_slugs(path: Path) -> list[str]:
    """Read board slugs, ignoring blank lines and # comments."""
    slugs: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        slug = line.split("#", 1)[0].strip().lower()
        if slug:
            slugs.append(slug)
    return slugs


def fetch_board(client: httpx.Client, slug: str) -> dict | None:
    """Return the board JSON, or None if the company isn't on Greenhouse."""
    resp = client.get(BOARD_URL.format(slug=slug), params={"content": "true"})
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return resp.json()


def save_raw(payload: dict, out_dir: Path, slug: str) -> Path:
    """Write the response gzipped. Same day + same slug overwrites (idempotent)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{slug}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)
    return path


def main() -> int:
    started = datetime.now(UTC)
    out_dir = RAW_DIR / started.strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)

    ok: dict[str, int] = {}
    missing: list[str] = []
    failed: dict[str, str] = {}

    headers = {"User-Agent": "Limen student project (non-commercial)"}
    with httpx.Client(timeout=30, headers=headers) as client:
        for i, slug in enumerate(load_slugs(COMPANIES_FILE)):
            if i:
                time.sleep(DELAY_SECONDS)
            try:
                payload = fetch_board(client, slug)
            except httpx.HTTPError as exc:
                failed[slug] = str(exc)
                print(f"FAIL {slug}: {exc}")
                continue
            if payload is None:
                missing.append(slug)
                print(f"404  {slug}")
                continue
            save_raw(payload, out_dir, slug)
            ok[slug] = len(payload.get("jobs", []))
            print(f"ok   {slug}: {ok[slug]} jobs")

    manifest = {
        "started_at": started.isoformat(),
        "finished_at": datetime.now(UTC).isoformat(),
        "ok": ok,
        "missing": missing,
        "failed": failed,
    }
    (out_dir / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        f"\n{len(ok)} boards, {sum(ok.values())} jobs, "
        f"{len(missing)} not on Greenhouse, {len(failed)} failed -> {out_dir}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
