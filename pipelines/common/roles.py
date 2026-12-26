"""v1 tech-role filter: keyword rules on the job title.

A heuristic on purpose. Phase 1 needs "good enough and explainable"; we will
measure it against a hand-labelled sample and replace it with title
clustering later. Exclusions win over inclusions.
"""

from __future__ import annotations

import re

INCLUDE = re.compile(
    r"\b("
    r"engineer(ing)?|developer|programmer|software|sre|site reliability|devops|devsecops|"
    r"data scien\w*|data engineer|data analyst|analytics engineer|machine learning|ml|ai|"
    r"deep learning|research scientist|applied scientist|computer vision|nlp|"
    r"security (engineer|analyst|architect)|infrastructure|platform|cloud|backend|"
    r"back-end|frontend|front-end|full[- ]?stack|mobile|ios|android|qa|sdet|test automation|"
    r"database|dba|architect"
    r")\b",
    re.I,
)

# Customer- or business-facing roles that borrow technical words.
EXCLUDE = re.compile(
    r"\b("
    r"sales|account (executive|manager)|business development|recruit\w*|talent|"
    r"marketing|counsel|legal|paralegal|payroll|accountant|accounting|finance|"
    r"customer success|partner manager|people partner|hr\b|office manager|executive assistant"
    r")\b",
    re.I,
)


INTERN = r"\bintern(?:ship)?s?\b|\bco-?op\b|working student|apprentice"
NEW_GRAD = r"new ?grad|graduate|junior|\bjr\b|entry[- ]level|early career|university"
_ENTRY = re.compile(f"{INTERN}|{NEW_GRAD}", re.I)


def is_entry_level(title: str) -> bool:
    return bool(_ENTRY.search(title))


# Titles nobody gets as a first job, however few years the ad mentions.
_ABOVE_ENTRY = re.compile(
    r"\b(?:senior|sr|staff|principal|distinguished|lead|director|head of|vp|chief)\b|"
    r"(?<!product )(?<!program )(?<!project )\bmanager\b",
    re.I,
)


def is_above_entry(title: str) -> bool:
    return bool(_ABOVE_ENTRY.search(title))


def is_tech_title(title: str) -> bool:
    return bool(INCLUDE.search(title)) and not EXCLUDE.search(title)


# Kinds of tech job, read from the title. The salary model uses every one that fits;
# role_of() below picks one.
FIELDS = [
    ("machine learning", r"machine learning|\bml\b|deep learning|(?:applied|research) scientist"),
    ("data", r"\bdata (?:scien\w+|engineer\w*|platform)|analytics engineer"),
    ("analyst", r"\banalyst\b"),
    ("security", r"security|\bsecops\b|privacy"),
    (
        "infrastructure",
        r"infrastructure|reliability|\bsre\b|platform|devops|distributed|kubernetes",
    ),
    ("customer-facing", r"solutions?\b|forward[- ]deployed|\bfde\b|pre-?sales|services|customer"),
    ("testing", r"\bqa\b|\bsdet\b|\btest(?:er|ing)?\b|quality"),
    ("support / IT", r"support|\bit\b|\bav\b|technician|help ?desk"),
    ("product manager", r"product manage"),
]

# The same role names as salary_predictions.role. The first match wins, most specific
# first: "ML Platform Engineer" is machine learning, not infrastructure.
_ROLE_ORDER = [
    ("product", "product manager"),
    ("machine-learning", "machine learning"),
    ("data-analyst", "analyst"),
    ("security", "security"),
    ("data", "data"),
    ("testing", "testing"),
    ("solutions", "customer-facing"),
    ("support", "support / IT"),
    ("infrastructure", "infrastructure"),
]
_FIELD = {name: re.compile(rx, re.I) for name, rx in FIELDS}
ROLES = [role for role, _ in _ROLE_ORDER] + ["software"]


def role_of(title: str) -> str:
    """One role per job, "software" when the title says nothing more specific."""
    return next((role for role, field in _ROLE_ORDER if _FIELD[field].search(title)), "software")
