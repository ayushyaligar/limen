"""How well does skill extraction work, and what does it find?

Read-only: runs pipelines/common/skills.py over the raw snapshots, no database needed.
Run it after every change to skills.txt. From the repo root:

    python -m pipelines.profile_skills                 # accuracy + most wanted skills
    python -m pipelines.profile_skills --errors        # every mistake on the labelled ads
    python -m pipelines.profile_skills --skill Go      # random matches, to check by eye

Accuracy is measured on skill_labels.json: 100 ads labelled by reading them (by Claude,
25 Dec 2026).
- precision: of the skills we report, how many does the ad really ask for?
- recall: of the skills the ad asks for, how many do we report?
"tuning" ads were used to write the rules, so their score flatters us. "test" ads were
labelled after the rules were frozen and scored once: precision 0.974, recall 0.934.
Their misses were then fixed, so today's "test" score is no longer independent either.
For a new honest number, label new ads. Skills marked "unsure" are not scored.
"""

from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path

from pipelines.common.load import read_day, snapshot_dir
from pipelines.common.skills import Mention, about_us_lines, dictionary, find_skills, skill_counts
from pipelines.run import SOURCES

LABELS = Path(__file__).with_name("skill_labels.json")
LABEL_DAY = "2026-12-25"  # the snapshot the labelled ads come from
EXTRACTS_ONLY = {"reed"}  # ~450 characters of each ad: not comparable with full text


def tech_ads(day: str | None = None) -> list[dict]:
    """Every tech ad with a full description, plus the skills found in it."""
    ads = []
    for name, source in SOURCES.items():
        folder = snapshot_dir(source, day)
        if name in EXTRACTS_ONLY or folder is None or not (folder / "_manifest.json").exists():
            continue
        for company, _, jobs in read_day(source, folder):
            postings = {p.source_id: p for p in map(source.to_posting, jobs) if p.is_tech}
            about = about_us_lines(
                [(p.raw_title, p.description_text) for p in postings.values()], company
            )
            for p in postings.values():
                found = find_skills(p.raw_title, p.description_text, company, about)
                ads.append(
                    {
                        "source": name,
                        "id": p.source_id,
                        "company": company,
                        "title": p.raw_title,
                        "found": found,
                    }
                )
    return ads


def distinct(ads: list[dict]) -> list[dict]:
    """One ad per company and title: the same job is often posted once per city."""
    seen: dict[tuple[str, str], dict] = {}
    for ad in ads:
        seen.setdefault((ad["company"], re.sub(r"\W+", " ", ad["title"].lower()).strip()), ad)
    return list(seen.values())


def score(ads: list[dict], labels: list[dict], show_errors: bool) -> None:
    by_id = {(ad["source"], ad["id"]): ad for ad in ads}
    known = {s.name for s in dictionary()}
    for group in ("tuning", "test"):
        right = extra = missed = missing_ads = 0
        errors = []
        for label in (x for x in labels if x["set"] == group):
            ad = by_id.get((label["source"], label["id"]))
            if ad is None:
                missing_ads += 1
                continue
            found: dict[str, Mention] = {m.skill: m for m in ad["found"]}
            wanted, unsure = set(label["skills"]), set(label["unsure"])
            wrong = found.keys() - wanted - unsure
            lost = wanted - found.keys()
            right += len(found.keys() & wanted)
            extra += len(wrong)
            missed += len(lost)
            where = f"{label['company']} | {label['title'][:45]}"
            errors += [f"  extra   {k}: '{found[k].words}'  ({where})" for k in sorted(wrong)]
            errors += [
                f"  missed  {k}{'' if k in known else ' [not in skills.txt]'}  ({where})"
                for k in sorted(lost)
            ]
        if not right:
            print(f"{group:<7} no labelled ads in this snapshot")
            continue
        print(
            f"{group:<7} precision {right / (right + extra):.3f}   "
            f"recall {right / (right + missed):.3f}   ({right} right, {extra} extra, "
            f"{missed} missed" + (f", {missing_ads} ads not on disk)" if missing_ads else ")")
        )
        if show_errors:
            print("\n".join(errors))


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m pipelines.profile_skills")
    parser.add_argument("--errors", action="store_true", help="list every labelled mistake")
    parser.add_argument("--skill", help="show random matches for one skill")
    args = parser.parse_args()

    ads = tech_ads(LABEL_DAY)
    if not ads:
        print(f"No snapshot for {LABEL_DAY} on disk.")
        return
    print(f"== Accuracy on labelled ads (snapshot {LABEL_DAY})")
    score(ads, json.loads(LABELS.read_text(encoding="utf-8")), args.errors)

    once = distinct(ads)
    counts = skill_counts([m.skill for m in ad["found"]] for ad in once)
    companies: Counter[str] = Counter()
    for skill, _ in {(m.skill, ad["company"]) for ad in once for m in ad["found"]}:
        companies[skill] += 1
    empty = sum(not ad["found"] for ad in once)
    print(f"\n== {len(ads)} tech ads, {len(once)} distinct, {empty} with no skill found")
    print(f"  {'':<28}{'ads':>6}{'share':>7}{'companies':>11}")
    for skill, n in counts.most_common(40):
        print(f"  {skill:<28}{n:>6}{100 * n / len(once):>6.0f}%{companies[skill]:>11}")

    if args.skill:
        hits = [(ad, m) for ad in once for m in ad["found"] if m.skill == args.skill]
        print(f"\n== {args.skill}: {len(hits)} ads, up to 20 at random")
        for ad, m in random.Random(7).sample(hits, min(20, len(hits))):
            at = m.line.find(m.words)
            print(f"  {ad['company']}: ...{m.line[max(0, at - 70) : at + 80]}")


if __name__ == "__main__":
    main()
