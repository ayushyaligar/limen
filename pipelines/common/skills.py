"""Which skills does a job ad ask for?

A dictionary matcher on purpose: every answer can be traced to the exact words in the ad
(`find_skills` returns them), so a wrong count can be explained and fixed. The list of
skills is in skills.txt; this file only holds the rules that decide whether a mention
counts:

1. Ordinary words ("Go", "R", "Spring") need programming words or other skills nearby.
2. A company's own product counts only when the ad asks for experience with it. Every
   Databricks ad says "Databricks"; few of them ask you to know it.
3. "About us" text that a company repeats across its ads is not what the job asks for.
4. "Work with our machine learning engineers" is about colleagues, and "a degree in
   Statistics" is about a degree. Neither is a skill the ad asks for.
5. Broad topics ("AI agents", "machine learning") in a paragraph about the team or product
   don't count either, unless it speaks to the reader. Named tools there do: "we run on
   Kafka" tells you what you would use.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection, Iterable
from dataclasses import dataclass
from functools import cache
from pathlib import Path

DICTIONARY = Path(__file__).with_name("skills.txt")

# company slug -> skills that are its own products
OWN_PRODUCTS = {
    "buildkite": {"Buildkite"},
    "celonis": {"Celonis"},
    "databricks": {"Databricks", "BI dashboards"},
    "datadog": {"Datadog", "Observability"},
    "elastic": {"Elasticsearch"},
    "figma": {"Figma"},
    "gitlab": {"GitLab"},
    "intercom": {"Salesforce"},  # its owner
    "n8n": {"Node.js"},  # its workflows are made of "nodes"
    "mongodb": {"MongoDB"},
    "supabase": {"Supabase", "PostgreSQL"},
    "vercel": {"Next.js"},
}

_URL = re.compile(r"https?://\S*[^\s.,;)]|\bwww\.\S*[^\s.,;)]|\S+@\S+\.\w+")
_ASKS = re.compile(
    r"experience|proficien|knowledge|familiar|expert|certif|hands-on|skill|understanding|"
    r"fluen|comfortable|background in|track record|ability to|strong |worked with|"
    r"built things|nice to have|a plus|bonus|years|eager|interest",
    re.I,
)
# Right beside a company's own product: "experience with Databricks", "MongoDB certification"
_ASKS_BEFORE = re.compile(
    r"\b(?:experience|proficien\w+|knowledge|(?<!get )familiar\w*|expert\w*|hands-on|skills?|"
    r"understanding|fluen\w+|certif\w+|built with|worked with|background)\b[^.;:]{0,30}$",
    re.I,
)
_ASKS_AFTER = re.compile(
    r"^[^.;:]{0,25}\b(?:certif\w+|experience|skills|knowledge|is a plus)\b", re.I
)
_YOU = re.compile(r"\byou(?:r|.ll|.re|.ve)?\b", re.I)
# Perks, investors and mission statements, whoever writes them
_NOT_THE_JOB = re.compile(
    r"\binvestors?\b.*\bvaluation\b|\bbenefits and resources\b|\bbuddy program|^our mission is|"
    r"\bour mission is to\b",
    re.I,
)
_ABOUT_US = re.compile(r"\b(?:we|we.re|we.ve|our|us)\b", re.I)
_COLLEAGUES = re.compile(
    r"[ -](?:\w+ )?(?:engineers|scientists|researchers|teams?|developers|specialists|"
    r"organi[sz]ations?|practitioners|experts)\b",
    re.I,
)
_DEGREE = re.compile(
    r"\bdegree\b|\bbachelor|\bmaster.?s\b|\bph\.?d\b|\bB\.?S\.?c?\b|\bM\.?S\.?c?\b"
)
_CODE_WORDS = re.compile(
    r"\bprogramming|\blanguages?\b|\bcod(?:e|ing)\b|\bbackend|\bback-end|\bmicroservices?|"
    r"\bdeveloper|\bframeworks?\b|\bwritten in|\bservices in|\bsystems programming",
    re.I,
)
# Topics rather than named tools: only these are affected by rules 4 and 5.
_FIELDS = {
    "Machine learning", "Statistics", "Robotics", "Cybersecurity", "Computer vision",
    "Data structures & algorithms", "Deep learning", "NLP", "Site reliability", "DevOps",
    "Networking", "iOS", "Android", "Salesforce", "IAM", "Embedded systems", "AI agents",
    "Observability", "LLMs", "Distributed systems", "Data pipelines", "Recommender systems",
}  # fmt: skip
_PARAGRAPH = 150  # characters; longer lines are prose, not a bullet point
_NEARBY = 60  # characters either side that count as "next to"


@dataclass(frozen=True)
class Skill:
    name: str
    category: str
    pattern: re.Pattern[str]
    needs_context: bool
    is_topic: bool  # broad ("Distributed systems"), not a tool ("Docker")
    # Lower-case text that must appear for the pattern to have a chance. Checking this
    # first is ~10x faster than running every pattern. Empty = always run the pattern.
    hints: tuple[str, ...]


@dataclass(frozen=True)
class Mention:
    skill: str
    words: str  # exactly what the ad says
    line: str  # where it says it


def _spelling(raw: str) -> str:
    if raw.startswith("/"):
        body = raw[1:-1]
    elif raw.startswith('"'):
        body = f"(?-i:{re.escape(raw[1:-1])})"
    else:
        body = re.escape(raw)
    # Whole words only. "+", "#" and "." matter: C is not C++, Java is not JavaScript.
    # A bare "-" after an ordinary word is checked in _in_context.
    return f"(?:{body})"


def _compile(spellings: Iterable[str]) -> re.Pattern[str]:
    either = "|".join(sorted(map(_spelling, spellings), key=len, reverse=True))
    return re.compile(rf"(?<![\w+#])(?:{either})(?![\w+#])", re.I)


@cache
def dictionary() -> tuple[Skill, ...]:
    skills, category = [], ""
    for raw in DICTIONARY.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("["):
            category = line.strip("[]")
            continue
        name, _, rest = line.partition(": ")
        spellings = [s.strip() for s in rest.split("; ")]
        has_regex = any(s.startswith("/") for s in spellings)
        skills.append(
            Skill(
                name=name.rstrip("*~"),
                category=category,
                pattern=_compile(spellings),
                needs_context=name.endswith("*"),
                is_topic=name.endswith("~"),
                hints=() if has_regex else tuple(s.strip('"').lower() for s in spellings),
            )
        )
    return tuple(skills)


@cache
def _languages() -> re.Pattern[str]:
    """Any unambiguous language name: the best evidence that a lone "C" is a language."""
    names = [s for s in dictionary() if s.category == "Languages" and not s.needs_context]
    return re.compile("|".join(s.pattern.pattern for s in names), re.I)


@cache
def _tools() -> re.Pattern[str]:
    names = [s for s in dictionary() if s.category != "Languages" and not s.needs_context]
    return re.compile("|".join(s.pattern.pattern for s in names), re.I)


def _in_context(skill: Skill, line: str, start: int, end: int) -> bool:
    after = line[end : end + 12]
    # Go-to-market, C-level, R&D, Series C, "Go to production", "Express yourself"
    if re.match(r"-|&|\s+(?:to|the|on|live|your|us|further|fast|bold|together)\b", after, re.I):
        return False
    before = line[max(0, start - 12) : start]
    if re.search(r"(?:series|tier|level|grade|vitamin|&|-)\s?$", before, re.I):
        return False
    near = line[max(0, start - _NEARBY) : start] + " | " + line[end : end + _NEARBY]
    if _languages().search(near):
        return True
    if len(skill.name) == 1:  # C and R: only another language is good enough
        return False
    return bool(_CODE_WORDS.search(near) or _tools().search(near))


def _key(line: str) -> str:
    return re.sub(r"\W+", " ", line.lower()).strip()


def about_us_lines(ads: Collection[tuple[str, str]], company: str) -> frozenset[str]:
    """Lines a company repeats across its ads to describe itself (rule 3).

    `ads` is (title, description) for all of one company's ads. Repetition alone is not
    enough, because requirements get repeated too ("Strong Python and C++"). A repeated
    line is dropped if it is a paragraph that names the company, or if it talks about the
    company or "us" without asking for anything. Short "our" lines stay: Monzo lists its
    tech stack that way ("AWS for most of our infrastructure").
    """
    titles: dict[str, set[str]] = {}
    text_of: dict[str, str] = {}
    for title, text in ads:
        for line in text.split("\n"):
            if len(line) > 40:
                titles.setdefault(_key(line), set()).add(_key(title))
                text_of[_key(line)] = line
    enough = max(3, 0.05 * len({_key(t) for t, _ in ads}))
    name = re.compile(rf"\b{re.escape(company)}", re.I)

    def describes_company(line: str) -> bool:
        paragraph = len(line) > _PARAGRAPH
        if name.search(line):
            return paragraph or not _ASKS.search(line)
        to_reader = _ASKS.search(line) or _YOU.search(line)  # "improve your team's services"
        return paragraph and bool(_ABOUT_US.search(line)) and not to_reader

    return frozenset(
        key
        for key, seen_in in titles.items()
        if len(seen_in) >= enough and describes_company(text_of[key])
    )


def _is_about_the_job(line: str, about_us: Collection[str]) -> bool:
    return bool(line) and not _NOT_THE_JOB.search(line) and _key(line) not in about_us


def find_skills(
    title: str, text: str, company: str = "", about_us: Collection[str] = ()
) -> list[Mention]:
    """Each skill the ad asks for, once, with the words that show it."""
    return read_ad(title, text, company, about_us)[0]


def read_ad(
    title: str, text: str, company: str = "", about_us: Collection[str] = ()
) -> tuple[list[Mention], list[frozenset[str]]]:
    """The skills an ad asks for, and its requirements: groups of tools where knowing
    any one is enough. "Python, Java or Go, plus Docker" -> {Python, Java, Go}, {Docker}.
    """
    own = OWN_PRODUCTS.get(company, set())
    lines = [title] + [
        _URL.sub(" ", line) for line in text.split("\n") if _is_about_the_job(line, about_us)
    ]
    whole = "\n".join(lines)
    lower = whole.lower()
    first: dict[str, tuple[int, Mention]] = {}
    tools: dict[int, list[tuple[int, int, str]]] = {}  # line number -> (start, end, tool)
    for skill in dictionary():
        if skill.hints and not any(h in lower for h in skill.hints):
            continue
        if not skill.pattern.search(whole):
            continue
        for i, line in enumerate(lines):
            for m in skill.pattern.finditer(line):
                if not _counts(skill, line, m, i == 0, own):
                    continue
                if skill.name not in first or i < first[skill.name][0]:
                    first[skill.name] = (i, Mention(skill.name, m.group(), line))
                if skill.is_topic:
                    break  # only the first one matters
                tools.setdefault(i, []).append((m.start(), m.end(), skill.name))
    groups = [g for i, hits in sorted(tools.items()) for g in _groups(lines[i], sorted(hits))]
    return [mention for _, mention in first.values()], _simplify(groups)


# "Python, Java or Go" / "Java/Kotlin" / "such as Terraform, Ansible" / "Kafka or similar"
_OR = re.compile(r"\bor\b|/", re.I)
_EXAMPLES = re.compile(
    r"(?:such as|\be\.?g\.?,?|for example|\blike|one of|"
    r"one or more(?: of)?|at least one|any of|either)"
    r"[^.;]{0,40}$",
    re.I,
)
# The list may end in things we don't track: "SAP, Zuora, or similar", "Go, and/or Storm"
_ENDS_IN_OR = re.compile(
    r"^(?:,?\s*(?!and\b)[\w+#.-]+(?:[ -](?!and\b)[\w+#]+){0,2}){0,3}?[\s,)]*(?:and/or|or|etc)\b",
    re.I,
)
_AND = re.compile(r"\band\b|&", re.I)
# "PostgreSQL, Redis, and clouds such as AWS or GCP" is two lists
_NEW_LIST = re.compile(r"[.;:]\s|[()]|^(?!.*\bor\b).*(?:such as|\blike\b|\be\.g|including)", re.I)
_LIST_GAP = 30  # characters between two items of the same list


def _groups(line: str, hits: list[tuple[int, int, str]]) -> list[frozenset[str]]:
    """Split one line's tools into requirements."""
    lists: list[list[tuple[int, int, str]]] = []
    for hit in hits:
        gap = line[lists[-1][-1][1] : hit[0]] if lists else ""
        if lists and len(gap) <= _LIST_GAP and not _NEW_LIST.search(gap):
            lists[-1].append(hit)
        else:
            lists.append([hit])
    groups = []
    for items in lists:
        gaps = [line[a[1] : b[0]] for a, b in zip(items, items[1:], strict=False)]
        all_of = any(_AND.search(g) for g in gaps)
        examples = _EXAMPLES.search(line[: items[0][0]])
        pick_one = (
            len(items) > 1
            and (
                any(_OR.search(g) for g in gaps)
                or (
                    not all_of and line[: items[0][0]].rstrip().endswith("(")
                )  # "clouds (AWS, GCP)"
                or (examples and not (all_of and len(items) == 2))  # "such as Kafka and Kubernetes"
                or (not all_of and _ENDS_IN_OR.search(line[items[-1][1] :]))
            )
        )
        names = [name for *_, name in items]
        groups += [frozenset(names)] if pick_one else [frozenset([n]) for n in names]
    return groups


def _simplify(groups: list[frozenset[str]]) -> list[frozenset[str]]:
    """Drop requirements another one already covers, so each tool is in at most one.
    If Python is needed anyway, "Python or Java" asks for nothing more."""
    kept: list[frozenset[str]] = []
    for group in sorted(groups, key=len):  # stable: same-sized groups stay in ad order
        if not any(group & other for other in kept):
            kept.append(group)
    return kept


def _counts(skill: Skill, line: str, m: re.Match, is_title: bool, own: set[str]) -> bool:
    if skill.name in own and (is_title or not _asked_beside(line, m)):
        return False
    if skill.needs_context and not _in_context(skill, line, m.start(), m.end()):
        return False
    if skill.name in _FIELDS and not is_title:
        if _COLLEAGUES.match(line, m.end()) or _DEGREE.search(line):
            return False
        if len(line) > _PARAGRAPH and not (_ASKS.search(line) or _YOU.search(line)):
            return False
    return True


def _asked_beside(line: str, m: re.Match) -> bool:
    """ "Experience with Databricks", but not "customers on their Databricks platform"."""
    return bool(_ASKS_BEFORE.search(line[: m.start()]) or _ASKS_AFTER.match(line[m.end() :]))


def skill_counts(ads: Iterable[Collection[str]]) -> Counter[str]:
    """How many ads ask for each skill."""
    return Counter(name for skills in ads for name in set(skills))
