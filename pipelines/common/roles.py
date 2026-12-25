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


def is_tech_title(title: str) -> bool:
    return bool(INCLUDE.search(title)) and not EXCLUDE.search(title)
