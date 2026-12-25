"""Turn a job title and country into numbers a model can multiply.

Every feature is 0 or 1. A row has exactly one level ("mid" when the title says
nothing) and any number of fields: "Senior ML Platform Engineer" is senior,
machine learning and infrastructure.

"mid" and "US" get no column. They are the starting point the others are measured
from; a column for every option would make them add up to 1 in each row, and
there would be no single best set of weights.
"""

from __future__ import annotations

import re

import numpy as np

from ml.training.data import Salaries

# "Product Manager" manages a product, not people.
_NOT_PEOPLE = r"(?:product|program|project|account|success|platform|partner|delivery|marketing)"

# The first match wins, so order matters: "Senior Staff" before "Staff" before "Senior".
LEVELS = [
    ("intern", r"\bintern(?:ship)?s?\b|\bco-?op\b|working student|apprentice"),
    ("new grad", r"new ?grad|graduate|junior|\bjr\b|entry[- ]level|early career|university"),
    ("director", r"director|\bvp\b|vice president|\bhead of\b|\bchief\b"),
    ("manager", r"\bmanager\b"),
    ("principal", r"principal|distinguished|(?:senior|sr\.?) staff"),
    ("staff", r"\bstaff\b"),
    ("senior", r"\bsenior\b|\bsr\b"),
    ("lead", r"\blead\b"),
]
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
OTHER_COUNTRIES = ("CA",)

_NOT_PEOPLE_MANAGER = re.compile(rf"\b{_NOT_PEOPLE}\s+manager\b", re.I)
_LEVELS = [(name, re.compile(rx, re.I)) for name, rx in LEVELS]
_FIELDS = [(name, re.compile(rx, re.I)) for name, rx in FIELDS]

NAMES = [n for n, _ in LEVELS] + [n for n, _ in FIELDS] + list(OTHER_COUNTRIES)


def level(title: str) -> str:
    text = _NOT_PEOPLE_MANAGER.sub(" ", title)
    return next((name for name, rx in _LEVELS if rx.search(text)), "mid")


def fields(title: str) -> set[str]:
    return {name for name, rx in _FIELDS if rx.search(title)}


def feature_matrix(rows: Salaries) -> np.ndarray:
    """One row per job, one column per entry in NAMES."""
    X = np.zeros((len(rows), len(NAMES)))
    column = {name: i for i, name in enumerate(NAMES)}
    for i, (title, country) in enumerate(zip(rows.title, rows.country, strict=True)):
        on = {level(title), country} | fields(title)
        for name in on & column.keys():
            X[i, column[name]] = 1.0
    return X
