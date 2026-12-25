"""Stage 1, shared by every source: fetch each company's board, save it untouched.

No cleaning happens here. If the cleaning code has a bug, we fix it and
re-run the loader from these files without fetching anything again.

Layout:  data/raw/<source>/<YYYY-MM-DD>/<slug>.json.gz  + _manifest.json
"""

from __future__ import annotations

import gzip
import json
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from pipelines.common.source import Source

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_ROOT = REPO_ROOT / "data" / "raw"
DELAY_SECONDS = 1.0  # one request per second per source: polite, still fast enough
ATTEMPTS = 3  # one slow answer should not cost a company's whole day
HEADERS = {"User-Agent": "Limen student project (non-commercial)"}


def raw_dir(source: str) -> Path:
    return RAW_ROOT / source


def companies_file(source: str) -> Path:
    return Path(__file__).resolve().parents[1] / source / "companies.txt"


def load_slugs(path: Path) -> list[str]:
    """Read board slugs, one per line, ignoring blank lines and # comments."""
    slugs: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        slug = line.split("#", 1)[0].strip().lower()
        if slug and slug not in slugs:
            slugs.append(slug)
    return slugs


def save_raw(payload: dict, out_dir: Path, slug: str) -> Path:
    """Write the response gzipped. Same day + same slug overwrites (idempotent)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{slug}.json.gz"
    with gzip.open(path, "wt", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False)
    return path


def fetch_with_retry(source: Source, client: httpx.Client, slug: str) -> dict | None:
    """Retry timeouts, dropped connections and server errors; other errors won't
    fix themselves, so they fail at once."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return source.fetch_board(client, slug)
        except httpx.HTTPError as exc:
            status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else None
            if attempt == ATTEMPTS or (status and status < 500 and status != 429):
                raise
            print(f"retry {slug}: {exc}")
            time.sleep(5 * attempt)
    raise AssertionError("unreachable")


def run_fetch(source: Source, slugs: list[str] | None = None) -> int:
    """Fetch every company for one source. Returns 1 if any board failed, else 0."""
    started = datetime.now(UTC)
    out_dir = raw_dir(source.name) / started.strftime("%Y-%m-%d")
    out_dir.mkdir(parents=True, exist_ok=True)
    slugs = slugs if slugs is not None else load_slugs(companies_file(source.name))

    ok: dict[str, int] = {}
    missing: list[str] = []
    failed: dict[str, str] = {}

    print(f"[{source.name}] {len(slugs)} boards")
    with httpx.Client(timeout=30, headers=HEADERS, follow_redirects=True) as client:
        for i, slug in enumerate(slugs):
            if i:
                time.sleep(DELAY_SECONDS)
            try:
                payload = fetch_with_retry(source, client, slug)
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
        "source": source.name,
        "started_at": started.isoformat(),
        "finished_at": datetime.now(UTC).isoformat(),
        "ok": ok,
        "missing": missing,
        "failed": failed,
    }
    (out_dir / "_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(
        f"[{source.name}] {len(ok)} boards, {sum(ok.values())} jobs, "
        f"{len(missing)} not found, {len(failed)} failed -> {out_dir}"
    )
    return 1 if failed else 0
