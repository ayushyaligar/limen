"""Find which job platform a company uses and where it hires tech people.

For every slug in pipelines/candidates.txt (or the ones you pass), try
Greenhouse, Lever and Ashby, and count tech openings per country. Prints a
table and saves everything to data/probe/<date>.json, so companies are
chosen on evidence, not guesses.

From the repo root:
    python -m pipelines.probe                   # all candidates
    python -m pipelines.probe canva atlassian   # just these

Slow on purpose (about half a second between requests). Read-only.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import httpx

from pipelines.common.fetch import HEADERS, REPO_ROOT, load_slugs
from pipelines.run import SOURCES

V1 = ["US", "CA", "GB", "DE", "NL", "IE", "AU", "SG"]
FOCUS = ["DE", "NL", "AU", "NZ"]  # the countries we're short on
CANDIDATES = Path(__file__).with_name("candidates.txt")
DELAY = 0.5


def probe(client: httpx.Client, slug: str) -> list[dict]:
    """Every platform where this slug has a board, with tech jobs per country."""
    found = []
    for source in SOURCES.values():
        if source.employer_of is not None:
            continue  # a job site, not company boards
        time.sleep(DELAY)
        try:
            payload = source.fetch_board(client, slug)
        except httpx.HTTPError as exc:
            print(f"  {source.name:<10} error: {exc}")
            continue
        if payload is None:
            continue
        jobs = payload.get("jobs", [])
        tech = [j for j in jobs if source.to_posting(j).is_tech]
        countries: Counter[str] = Counter()
        for job in tech:
            for code in {p.country_code for p in source.to_places(job)}:
                countries[code or "??"] += 1
        found.append(
            {
                "source": source.name,
                "jobs": len(jobs),
                "tech": len(tech),
                "countries": dict(countries),
            }
        )
    return found


def main() -> int:
    slugs = [s.lower() for s in sys.argv[1:]] or load_slugs(CANDIDATES)
    results: dict[str, list[dict]] = {}
    print(f"Probing {len(slugs)} companies on {', '.join(SOURCES)}\n")
    print(
        f"{'company':<18}{'platform':<12}{'jobs':>5}{'tech':>6}  "
        + " ".join(f"{c:>4}" for c in V1 + ["NZ"])
    )
    with httpx.Client(timeout=30, headers=HEADERS, follow_redirects=True) as client:
        for slug in slugs:
            results[slug] = probe(client, slug)
            if not results[slug]:
                print(f"{slug:<18}{'-':<12}")
            for r in results[slug]:
                counts = " ".join(f"{r['countries'].get(c, 0):>4}" for c in V1 + ["NZ"])
                print(f"{slug:<18}{r['source']:<12}{r['jobs']:>5}{r['tech']:>6}  {counts}")

    out = REPO_ROOT / "data" / "probe" / f"{datetime.now(UTC):%Y-%m-%d}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")

    useful = sorted(
        (
            (sum(r["countries"].get(c, 0) for c in FOCUS), slug, r["source"])
            for slug, rs in results.items()
            for r in rs
        ),
        reverse=True,
    )
    print(f"\nBest for {', '.join(FOCUS)} (tech openings there):")
    for n, slug, src in useful[:25]:
        if n:
            print(f"  {n:>4}  {slug} ({src})")
    print(f"\nSaved {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
