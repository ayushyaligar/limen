"""Stage 2, shared by every source: load one day's raw snapshot into Postgres.

Re-runnable: loading the same day twice gives the same database. The
snapshot time comes from the fetch manifest, not from "now", so results
don't depend on when you happen to run the loader.

Speed: each company is loaded with a handful of batched statements instead
of three queries per job. psycopg's executemany() sends a whole batch in one
pipelined round trip, which is what took the loader from minutes to seconds.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import psycopg

from pipelines.common.fetch import raw_dir
from pipelines.common.model import Posting
from pipelines.common.pay import extract_pays
from pipelines.common.roles import role_of
from pipelines.common.signals import read_signals
from pipelines.common.skills import about_us_lines, dictionary, read_ad
from pipelines.common.source import Source

UPSERT_COMPANY = """
INSERT INTO companies (name, ats, board_slug, last_fetched_at)
VALUES (%(name)s, %(ats)s, %(slug)s, %(ts)s)
ON CONFLICT (ats, board_slug) DO UPDATE SET
    name = EXCLUDED.name,
    last_fetched_at = GREATEST(companies.last_fetched_at, EXCLUDED.last_fetched_at)
RETURNING id
"""

UPSERT_POSTING = """
INSERT INTO job_postings (
    source, source_id, company_id, raw_title, department, raw_location, url,
    description_text, first_published_at, source_updated_at, is_tech,
    salary_min, salary_max, salary_currency, salary_period, salary_source,
    experience, is_entry_level, visa, visa_country, is_restricted, is_course_ad, role,
    first_seen_at, last_seen_at
) VALUES (
    %(source)s, %(source_id)s, %(company_id)s, %(raw_title)s, %(department)s,
    %(raw_location)s, %(url)s, %(description_text)s, %(first_published_at)s,
    %(source_updated_at)s, %(is_tech)s,
    %(salary_min)s, %(salary_max)s, %(salary_currency)s, %(salary_period)s, %(salary_source)s,
    %(experience)s, %(is_entry_level)s, %(visa)s, %(visa_country)s, %(is_restricted)s,
    %(is_course_ad)s, %(role)s,
    %(ts)s, %(ts)s
)
ON CONFLICT (source, source_id) DO UPDATE SET
    company_id = EXCLUDED.company_id,
    raw_title = EXCLUDED.raw_title,
    department = EXCLUDED.department,
    raw_location = EXCLUDED.raw_location,
    url = EXCLUDED.url,
    description_text = EXCLUDED.description_text,
    first_published_at = EXCLUDED.first_published_at,
    source_updated_at = EXCLUDED.source_updated_at,
    is_tech = EXCLUDED.is_tech,
    salary_min = EXCLUDED.salary_min,
    salary_max = EXCLUDED.salary_max,
    salary_currency = EXCLUDED.salary_currency,
    salary_period = EXCLUDED.salary_period,
    salary_source = EXCLUDED.salary_source,
    experience = EXCLUDED.experience,
    is_entry_level = EXCLUDED.is_entry_level,
    visa = EXCLUDED.visa,
    visa_country = EXCLUDED.visa_country,
    is_restricted = EXCLUDED.is_restricted,
    is_course_ad = EXCLUDED.is_course_ad,
    role = EXCLUDED.role,
    first_seen_at = LEAST(job_postings.first_seen_at, EXCLUDED.first_seen_at),
    last_seen_at = GREATEST(job_postings.last_seen_at, EXCLUDED.last_seen_at)
"""

CLOSE_UNSEEN = """
WITH seen AS (
    UPDATE companies SET last_fetched_at = GREATEST(last_fetched_at, %(ts)s)
    WHERE ats = %(ats)s RETURNING id, last_fetched_at
)
UPDATE job_postings jp SET is_active = (jp.last_seen_at >= seen.last_fetched_at)
FROM seen WHERE jp.company_id = seen.id
"""

INSERT_SALARY = """
INSERT INTO posting_salaries (
    posting_id, position, country_code, low, high, currency, period,
    period_is_inferred, kind, origin, label
) VALUES (
    %(posting_id)s, %(position)s, %(country_code)s, %(low)s, %(high)s, %(currency)s,
    %(period)s, %(period_is_inferred)s, %(kind)s, %(origin)s, NULLIF(%(label)s, '')
)
"""

INSERT_SKILL = """
INSERT INTO posting_skills (posting_id, skill_id, requirement, words)
VALUES (%(posting_id)s, %(skill_id)s, %(requirement)s, %(words)s)
"""

UPSERT_SKILL = """
INSERT INTO skills (name, category, is_topic) VALUES (%s, %s, %s)
ON CONFLICT (name) DO UPDATE SET category = EXCLUDED.category, is_topic = EXCLUDED.is_topic
"""

# Active = seen in the company's most recent snapshot.
REFRESH_ACTIVE = """
UPDATE job_postings jp
SET is_active = (jp.last_seen_at >= c.last_fetched_at)
FROM companies c
WHERE jp.company_id = c.id AND c.id = %(company_id)s
"""


def snapshot_dir(source: Source, date: str | None = None) -> Path | None:
    """The given day's snapshot, or the latest one on disk (None if there are none)."""
    root = raw_dir(source.name)
    if date:
        return root / date
    if not root.exists():
        return None
    days = sorted(p for p in root.iterdir() if (p / "_manifest.json").exists())
    return days[-1] if days else None


def pending_days(conn: psycopg.Connection, source: Source) -> list[Path]:
    """Snapshots to load, oldest first: the last one loaded (again, so new cleaning
    code takes effect) and any newer ones. If the database was down for a few
    evenings, those days still count towards first_seen / last_seen."""
    root = raw_dir(source.name)
    days = sorted(p.parent for p in root.glob("*/_manifest.json"))
    last = conn.execute(
        "SELECT max(last_fetched_at) FROM companies WHERE ats = %s", (source.name,)
    ).fetchone()[0]
    if last is None:
        return days
    return [d for d in days if _started_at(d) >= last]


def _started_at(day: Path) -> datetime:
    manifest = json.loads((day / "_manifest.json").read_text(encoding="utf-8"))
    return datetime.fromisoformat(manifest["started_at"])


def read_day(source: Source, day: Path) -> Iterator[tuple[str, str, list[dict]]]:
    """(company slug, company name, raw jobs) for each company in one day's snapshot.
    Only boards that fetched successfully."""
    manifest = json.loads((day / "_manifest.json").read_text(encoding="utf-8"))
    by_employer: dict[str, tuple[str, dict[str, dict]]] = {}
    for slug in sorted(manifest["ok"]):
        with gzip.open(day / f"{slug}.json.gz", "rt", encoding="utf-8") as fh:
            payload = json.load(fh)
        jobs = payload.get("jobs", [])
        if source.employer_of is None:
            yield slug, source.company_name(payload, slug), jobs
            continue
        for job in jobs:  # searches overlap: keep each job once, under its employer
            key, name = source.employer_of(job)
            by_employer.setdefault(key, (name, {}))[1][source.to_posting(job).source_id] = job
    for key, (name, jobs_by_id) in by_employer.items():
        yield key, name, list(jobs_by_id.values())


def sync_skills(conn: psycopg.Connection) -> None:
    """Make the skills table match skills.txt. Ids stay the same for skills that stay."""
    with conn.transaction(), conn.cursor() as cur:
        cur.executemany(UPSERT_SKILL, [(s.name, s.category, s.is_topic) for s in dictionary()])
        cur.execute("DELETE FROM skills WHERE name <> ALL(%s)", ([s.name for s in dictionary()],))


def skill_rows(postings: list[Posting], company: str) -> list[dict]:
    """One row per skill a tech ad asks for. Tools that can stand in for each other
    ("Python, Java or Go") share a requirement number; NULL = a topic, or a tool that
    another requirement already covers."""
    tech = [p for p in postings if p.is_tech]
    about = about_us_lines([(p.raw_title, p.description_text) for p in tech], company)
    rows = []
    for p in tech:
        mentions, requirements = read_ad(p.raw_title, p.description_text, company, about)
        number = {name: i for i, group in enumerate(requirements) for name in group}
        rows += [
            {
                "source_id": p.source_id,
                "skill": m.skill,
                "requirement": number.get(m.skill),
                "words": m.words,
            }
            for m in mentions
        ]
    return rows


def load_company(
    conn: psycopg.Connection, source: Source, slug: str, name: str, jobs: list[dict], ts: datetime
) -> tuple[int, int]:
    # Translate first, outside the transaction: a bad record fails fast.
    postings = [source.to_posting(job) for job in jobs]
    places = [source.to_places(job) for job in jobs]
    pays = [
        extract_pays(p, pl, source.pay_boxes(job))
        for p, pl, job in zip(postings, places, jobs, strict=True)
    ]
    # A board can list the same job twice; keep the last copy.
    unique = {p.source_id: (p, pl, py) for p, pl, py in zip(postings, places, pays, strict=True)}

    skills = skill_rows([p for p, *_ in unique.values()], slug) if source.full_text else []

    with conn.transaction():
        company_id = conn.execute(
            UPSERT_COMPANY,
            {
                "name": name,
                "ats": source.name,
                "slug": slug,
                "ts": ts,
            },
        ).fetchone()[0]

        with conn.cursor() as cur:
            cur.executemany(
                UPSERT_POSTING,
                [
                    {
                        **p.__dict__,
                        **read_signals(p.raw_title, p.description_text).__dict__,
                        "role": role_of(p.raw_title) if p.is_tech else None,
                        "company_id": company_id,
                        "ts": ts,
                    }
                    for p, *_ in unique.values()
                ],
            )
            # One query to learn the database ids of everything we just wrote.
            ids = dict(
                cur.execute(
                    "SELECT source_id, id FROM job_postings"
                    " WHERE source = %s AND source_id = ANY(%s)",
                    (source.name, list(unique)),
                ).fetchall()
            )
            # Locations are fully derived from the raw job: replace, don't merge.
            cur.execute(
                "DELETE FROM posting_locations WHERE posting_id = ANY(%s)", (list(ids.values()),)
            )
            cur.executemany(
                "INSERT INTO posting_locations"
                " (posting_id, position, raw_part, city, country_code, is_remote)"
                " VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (ids[sid], i, pl.raw_part, pl.city, pl.country_code, pl.is_remote)
                    for sid, (_, places_, _) in unique.items()
                    for i, pl in enumerate(places_)
                ],
            )
            # Pay ranges are derived the same way, so they are replaced too.
            cur.execute(
                "DELETE FROM posting_salaries WHERE posting_id = ANY(%s)", (list(ids.values()),)
            )
            cur.executemany(
                INSERT_SALARY,
                [
                    {**pay.__dict__, "posting_id": ids[sid], "position": i}
                    for sid, (_, _, pays_) in unique.items()
                    for i, pay in enumerate(pays_)
                ],
            )
            # And so are skills.
            cur.execute(
                "DELETE FROM posting_skills WHERE posting_id = ANY(%s)", (list(ids.values()),)
            )
            skill_ids = dict(cur.execute("SELECT name, id FROM skills").fetchall())
            cur.executemany(
                INSERT_SKILL,
                [
                    {
                        **row,
                        "posting_id": ids[row["source_id"]],
                        "skill_id": skill_ids[row["skill"]],
                    }
                    for row in skills
                ],
            )
        conn.execute(REFRESH_ACTIVE, {"company_id": company_id})
    return len(unique), sum(p.is_tech for p, *_ in unique.values())


def run_load(conn: psycopg.Connection, source: Source, date: str | None = None) -> tuple[int, int]:
    """Load one source: the given day, or everything pending. Returns the newest
    snapshot's (jobs, tech jobs)."""
    days = [raw_dir(source.name) / date] if date else pending_days(conn, source)
    days = [d for d in days if (d / "_manifest.json").exists()]
    if not days:
        print(f"[{source.name}] no snapshot to load")
        return 0, 0
    sync_skills(conn)
    return [_load_day(conn, source, day) for day in days][-1]


def _load_day(conn: psycopg.Connection, source: Source, day: Path) -> tuple[int, int]:
    manifest = json.loads((day / "_manifest.json").read_text(encoding="utf-8"))
    ts = datetime.fromisoformat(manifest["started_at"])
    total = total_tech = companies = 0
    for slug, name, jobs in read_day(source, day):
        n, tech = load_company(conn, source, slug, name, jobs, ts)
        total, total_tech, companies = total + n, total_tech + tech, companies + 1
        if source.employer_of is None:
            print(f"[{source.name}] {slug:<16} {n:>5} jobs  {tech:>5} tech")
    if source.employer_of is not None and manifest["ok"] and not manifest["failed"]:
        # An employer with no jobs today never came up above, so close its old ones here.
        conn.execute(CLOSE_UNSEEN, {"ats": source.name, "ts": ts})
        print(f"[{source.name}] {companies} employers")
    print(f"[{source.name}] loaded {day.name}: {total} jobs ({total_tech} tech)")
    return total, total_tech
