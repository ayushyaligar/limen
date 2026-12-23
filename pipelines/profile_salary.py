"""How much salary data do we have, and in what shape?

Read-only: runs the real extraction (pipelines/common/pay.py) over the raw
snapshots, so it needs no database. Use it to see what a parser change does
before loading it. Run from the repo root:

    python -m pipelines.profile_salary               # latest snapshot of each source
    python -m pipelines.profile_salary --samples 15  # also print text matches to eyeball
"""

from __future__ import annotations

import argparse
import gzip
import json
import random
from collections import Counter, defaultdict

from pipelines.common.load import snapshot_dir
from pipelines.common.pay import CURRENCY_OF, ROUGH_USD, extract_pays
from pipelines.run import SOURCES

V1 = ("US", "GB", "DE", "CA", "SG", "IE", "AU", "NL")
ORIGINS = ("field", "box", "text")


def collect() -> list[dict]:
    rows = []
    for name, source in SOURCES.items():
        day = snapshot_dir(source)
        if day is None:
            continue
        manifest = json.loads((day / "_manifest.json").read_text(encoding="utf-8"))
        for slug in sorted(manifest["ok"]):
            with gzip.open(day / f"{slug}.json.gz", "rt", encoding="utf-8") as fh:
                jobs = json.load(fh)["jobs"]
            found = {}
            for job in jobs:
                p, places = source.to_posting(job), source.to_places(job)
                found[p.source_id] = {
                    "source": name,
                    "id": p.source_id,
                    "day": day.name,
                    "company": slug,
                    "title": p.raw_title,
                    "tech": p.is_tech,
                    "countries": {pl.country_code for pl in places if pl.country_code},
                    "pays": extract_pays(p, places, source.pay_boxes(job)),
                }
            rows.extend(found.values())
    return rows


def origin(row: dict) -> str | None:
    return row["pays"][0].origin if row["pays"] else None


def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}%" if d else "-"


def report(rows: list[dict]) -> None:
    print("Snapshots:", ", ".join(sorted({f"{r['source']} {r['day']}" for r in rows})))
    tech = [r for r in rows if r["tech"]]
    for name, group in (("ALL postings", rows), ("TECH postings", tech)):
        print(f"\n== {name}: {len(group)}")
        for src in SOURCES:
            t = Counter(origin(r) for r in group if r["source"] == src)
            counts = "  ".join(f"{o} {t[o]:>5}" for o in ORIGINS)
            print(f"  {src:<11}{t.total():>6}  {counts}  none {t[None]:>5}")
        with_pay = sum(bool(r["pays"]) for r in group)
        print(f"  with pay: {with_pay} ({pct(with_pay, len(group))})")

    print("\n== TECH, per v1 country (a posting counts in each country it lists)")
    print("   'usable' = has a range we can attribute to that country")
    print(f"  {'':<4}{'tech':>6}{'usable':>8}{'':>6}{'base':>6}{'companies':>11}   largest")
    for c in V1:
        g = [r for r in tech if c in r["countries"]]
        usable = [r for r in g if any(p.country_code == c for p in r["pays"])]
        base = [r for r in g if any(p.country_code == c and p.kind == "base" for p in r["pays"])]
        comp = Counter(r["company"] for r in usable)
        top = " ".join(f"{k} {pct(v, len(usable))}" for k, v in comp.most_common(1))
        print(
            f"  {c:<4}{len(g):>6}{len(usable):>8}{pct(len(usable), len(g)):>6}"
            f"{len(base):>6}{len(comp):>11}   {top}"
        )

    print("\n== TECH: currency x period, counted in postings")
    table: dict[str, Counter] = defaultdict(Counter)
    for r in tech:
        for cur, per in {(p.currency, p.period) for p in r["pays"]}:
            table[cur][per] += 1
    for cur, per in sorted(table.items(), key=lambda kv: -kv[1].total()):
        print(f"  {cur:<4}", "  ".join(f"{k} {v}" for k, v in per.most_common()))

    pays = [p for r in tech for p in r["pays"]]
    print(f"\n== TECH: {len(pays)} ranges")
    print("  postings with 2+ ranges:", sum(len(r["pays"]) > 1 for r in tech))
    print("  kind:", dict(Counter(p.kind for p in pays)))
    print("  period inferred:", sum(p.period_is_inferred for p in pays))
    print("  country unclear:", sum(p.country_code is None for p in pays))
    print("  single figure (low == high):", sum(p.low == p.high for p in pays))
    odd = [
        (r, p)
        for r in tech
        for p in r["pays"]
        if p.period == "year" and not 13_000 <= p.high * ROUGH_USD[p.currency] <= 800_000
    ]
    print("  yearly values worth a look:", len(odd))
    for r, p in odd[:10]:
        print(f"    {r['company']} | {r['title'][:50]} | {p.low:g}-{p.high:g} {p.currency}")
    mismatched = sum(
        p.country_code is not None and CURRENCY_OF[p.country_code] != p.currency for p in pays
    )
    print("  currency not the country's own:", mismatched)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m pipelines.profile_salary")
    parser.add_argument("--samples", type=int, default=0, help="print N random text matches")
    args = parser.parse_args()
    rows = collect()
    report(rows)
    if args.samples:
        random.seed(7)
        hits = [(r, p) for r in rows if r["tech"] for p in r["pays"] if p.origin == "text"]
        print(f"\n== {args.samples} random text matches (of {len(hits)})")
        for r, p in random.sample(hits, min(args.samples, len(hits))):
            print(
                f"  {r['company']} {sorted(r['countries'])} -> {p.country_code} "
                f"{p.low:g}-{p.high:g} {p.currency}/{p.period} {p.kind}\n      ...{p.label[-110:]}"
            )


if __name__ == "__main__":
    main()
