"""The skill gap: which jobs a student already matches, and what to learn next.

How a job counts as a match:
- An ad's tools are grouped into requirements. "Python, Java or Go" is one requirement,
  met by any of them (pipelines/common/skills.py finds the groups).
- You match a job when you meet at least half of its requirements. Ads list wishes as
  well as musts, so asking for all of them would match almost nothing.
- A skill "opens" a job when you don't match it today but would with that one skill.

Counts are of distinct ads at the companies we track, never "all jobs". Topics
("distributed systems") are reported, but not used for matching.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from app.countries import V1_COUNTRIES
from app.db import pool

router = APIRouter(prefix="/skills", tags=["skills"])

# A skill only a couple of companies ask for (often their own product) is not advice.
MIN_COMPANIES = 3
# Below this many jobs, one more ad could change the advice. The page says so.
FEW_JOBS = 20
EXAMPLES = 3

Role = Literal[
    "software",
    "machine-learning",
    "data",
    "data-analyst",
    "security",
    "infrastructure",
    "solutions",
    "testing",
    "support",
    "product",
]

# The same job is often posted once per city: keep one per company and title. Reed is
# left out because it only gives an extract of each ad.
ADS_SQL = """
SELECT DISTINCT ON (jp.company_id, lower(jp.raw_title))
       jp.id, jp.company_id, c.name, jp.raw_title, jp.url, jp.experience
FROM job_postings jp
JOIN companies c ON c.id = jp.company_id
WHERE jp.is_tech AND jp.is_active AND jp.source <> 'reed'
  AND (%(role)s::text IS NULL OR jp.role = %(role)s)
  AND EXISTS (SELECT 1 FROM posting_locations pl
              WHERE pl.posting_id = jp.id AND pl.country_code = ANY(%(countries)s))
ORDER BY jp.company_id, lower(jp.raw_title), jp.id
"""
SKILLS_SQL = """
SELECT ps.posting_id, s.name, ps.requirement
FROM posting_skills ps JOIN skills s ON s.id = ps.skill_id
WHERE ps.posting_id = ANY(%s)
"""
DICTIONARY_SQL = "SELECT name, category, is_topic FROM skills"


@dataclass(frozen=True)
class Ad:
    company_id: int
    company: str
    title: str
    url: str | None
    skills: frozenset[str]  # everything it mentions, topics included
    experience: str | None  # 'entry' | 'early' | 'experienced' | None = doesn't say
    requirements: tuple[frozenset[str], ...]  # any tool in a group meets that requirement


@dataclass(frozen=True)
class SkillData:
    """Query results. Loaded by a dependency, so tests can swap in fake data."""

    ads: list[Ad]
    dictionary: dict[str, tuple[str, bool]]  # name -> (category, is_topic)


class Piece(BaseModel):
    name: str
    category: str
    asked_by: int  # distinct ads that mention it
    share: float  # of all ads in this selection
    companies: int


class Pieces(BaseModel):
    ads: int
    companies: int
    tools: list[Piece]
    topics: list[Piece]


class Example(BaseModel):
    company: str
    title: str
    url: str | None


class Suggestion(BaseModel):
    name: str
    category: str
    opens: int  # jobs you would match with this one skill, and don't today
    asked_by: int
    companies: int
    mostly: str | None  # the company behind more than half of `opens`, if there is one


class NextStep(Suggestion):
    examples: list[Example]
    topics: list[str]  # what the jobs it opens also expect, and the student hasn't got


class Topic(BaseModel):
    name: str
    asked_by: int
    share: float


class LevelCounts(BaseModel):
    """Distinct ads behind each choice on the page. Each one includes the one before."""

    entry: int
    early: int
    all: int


class Gap(BaseModel):
    have: list[str]
    unknown: list[str]  # sent by the page, but no longer in our dictionary
    ads: int  # distinct ads in this selection
    ads_with_tools: int  # the ones that name at least one tool: only these can match
    matches: int
    next: NextStep | None
    suggestions: list[Suggestion]
    topics: list[Topic]  # broad areas these jobs mention, most wanted first
    levels: LevelCounts
    few_jobs: bool


def load_skill_data(
    country: Annotated[
        list[str] | None, Query(description="ISO codes; leave out for all 8 launch countries")
    ] = None,
    role: Role | None = None,
) -> SkillData:
    countries = [c.upper() for c in country or V1_COUNTRIES]
    if unknown := set(countries) - V1_COUNTRIES.keys():
        raise HTTPException(404, f"Not a launch country: {', '.join(sorted(unknown))}")
    with pool.connection() as conn:
        rows = conn.execute(ADS_SQL, {"countries": countries, "role": role}).fetchall()
        skills = conn.execute(SKILLS_SQL, ([r[0] for r in rows],)).fetchall()
        dictionary = conn.execute(DICTIONARY_SQL).fetchall()

    mentioned: dict[int, set[str]] = defaultdict(set)
    groups: dict[int, dict[int, set[str]]] = defaultdict(lambda: defaultdict(set))
    for posting_id, name, requirement in skills:
        mentioned[posting_id].add(name)
        if requirement is not None:
            groups[posting_id][requirement].add(name)
    return SkillData(
        ads=[
            Ad(
                company_id=company_id,
                company=company,
                title=title,
                url=url,
                skills=frozenset(mentioned[id_]),
                experience=experience,
                requirements=tuple(frozenset(g) for g in groups[id_].values()),
            )
            for id_, company_id, company, title, url, experience in rows
        ],
        dictionary={name: (category, is_topic) for name, category, is_topic in dictionary},
    )


# Limen is mainly for students, so the first job is where every page starts.
Level = Literal["entry", "early", "all"]
INCLUDES = {"entry": {"entry"}, "early": {"entry", "early"}}


def at_level(ads: list[Ad], level: Level) -> list[Ad]:
    return ads if level == "all" else [ad for ad in ads if ad.experience in INCLUDES[level]]


def enough(met: int, requirements: int) -> bool:
    return met * 2 >= requirements


def count_mentions(ads: list[Ad]) -> tuple[Counter[str], dict[str, set[int]]]:
    asked_by: Counter[str] = Counter()
    companies: dict[str, set[int]] = defaultdict(set)
    for ad in ads:
        for name in ad.skills:
            asked_by[name] += 1
            companies[name].add(ad.company_id)
    return asked_by, companies


@router.get("", response_model=Pieces)
def pieces(data: Annotated[SkillData, Depends(load_skill_data)], level: Level = "entry") -> Pieces:
    """The puzzle pieces, most wanted first."""
    ads = at_level(data.ads, level)
    asked_by, companies = count_mentions(ads)
    tools, topics = [], []
    for name, n in sorted(asked_by.items(), key=lambda kv: (-kv[1], kv[0])):
        category, is_topic = data.dictionary[name]
        (topics if is_topic else tools).append(
            Piece(
                name=name,
                category=category,
                asked_by=n,
                share=round(n / len(ads), 3),
                companies=len(companies[name]),
            )
        )
    return Pieces(
        ads=len(ads),
        companies=len({ad.company_id for ad in ads}),
        tools=tools,
        topics=topics,
    )


@router.get("/gap", response_model=Gap)
def gap(
    data: Annotated[SkillData, Depends(load_skill_data)],
    have: Annotated[list[str] | None, Query(description="skills the student has")] = None,
    level: Level = "entry",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Gap:
    wanted = list(dict.fromkeys(have or []))
    known = {name for name in wanted if name in data.dictionary}
    ads = at_level(data.ads, level)
    asked_by, companies = count_mentions(ads)
    # In a small country, "three companies want it" would rule out everything.
    min_companies = min(MIN_COMPANIES, len({ad.company_id for ad in ads}))

    matches = 0
    opened: dict[str, list[Ad]] = defaultdict(list)
    with_tools = [ad for ad in ads if ad.requirements]
    for ad in with_tools:
        missing = [group for group in ad.requirements if not group & known]
        met = len(ad.requirements) - len(missing)
        if enough(met, len(ad.requirements)):
            matches += 1
        elif enough(met + 1, len(ad.requirements)):
            for name in frozenset().union(*missing):
                opened[name].append(ad)

    ranked = sorted(
        (
            Suggestion(
                name=name,
                category=data.dictionary[name][0],
                opens=len(opened.get(name, [])),
                asked_by=n,
                companies=len(companies[name]),
                mostly=_mostly(opened.get(name, [])),
            )
            for name, n in asked_by.items()
            if name not in known
            and not data.dictionary[name][1]
            and len(companies[name]) >= min_companies
        ),
        key=lambda s: (-s.opens, -s.asked_by, s.name),
    )
    # When one company posts most of the jobs a skill opens, that is one employer's taste,
    # not advice, so the headline prefers a skill that several companies want.
    opening = [s for s in ranked if s.opens]
    best = next((s for s in opening if not s.mostly), opening[0] if opening else None)
    return Gap(
        have=[name for name in wanted if name in known],
        unknown=[name for name in wanted if name not in known],
        ads=len(ads),
        ads_with_tools=len(with_tools),
        matches=matches,
        next=NextStep(
            **best.model_dump(),
            examples=_examples(opened[best.name]),
            topics=_topics(opened[best.name], data, known),
        )
        if best
        else None,
        suggestions=ranked[:limit],
        topics=[
            Topic(name=name, asked_by=n, share=round(n / len(ads), 3))
            for name, n in sorted(asked_by.items(), key=lambda kv: (-kv[1], kv[0]))
            if data.dictionary[name][1]
        ],
        levels=LevelCounts(
            entry=len(at_level(data.ads, "entry")),
            early=len(at_level(data.ads, "early")),
            all=len(data.ads),
        ),
        few_jobs=len(ads) < FEW_JOBS,
    )


def _topics(ads: list[Ad], data: SkillData, known: set[str]) -> list[str]:
    """Up to three topics that at least a quarter of these jobs mention."""
    counts = Counter(t for ad in ads for t in ad.skills - known if data.dictionary[t][1])
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [name for name, n in ranked if n * 4 >= len(ads)][:3]


def _mostly(ads: list[Ad]) -> str | None:
    if not ads:
        return None
    company, n = Counter(ad.company for ad in ads).most_common(1)[0]
    return company if n * 2 > len(ads) else None


def _examples(ads: list[Ad]) -> list[Example]:
    """A few of the jobs it opens, each at a different company."""
    by_company = {ad.company_id: ad for ad in reversed(ads)}
    return [
        Example(company=ad.company, title=ad.title, url=ad.url)
        for ad in sorted(by_company.values(), key=lambda ad: ad.company)[:EXAMPLES]
    ]
