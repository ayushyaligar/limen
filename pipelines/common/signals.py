"""Facts in a job ad that decide whether an international student can take the job.

Only what the ad itself says. Most ads say nothing about visas, and "not mentioned" is
kept apart from "no": this is about job ads, not immigration rules (those come in
Phase 5, from official sources).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from pipelines.common.pay import named_country
from pipelines.common.roles import is_entry_level

_SENTENCE = re.compile(r"(?<=[.!?;])\s+(?=[A-Z✅•-])|\n+")

# About visas or the right to work, not "executive sponsor" or a sponsored event.
_VISA = re.compile(r"\bvisas?\b|immigration|right to work|authori[sz]|sponsorship", re.I)
_NO = re.compile(
    r"\b(?:not|unable|cannot|can.t|won.t|no)\b.{0,70}\bsponsor|"
    r"\bsponsorship\b.{0,25}\b(?:not|unavailable)\b|"
    r"\bwithout\b.{0,40}\b(?:need|requir\w+)\b.{0,30}\bsponsorship",
    re.I,
)
_YES = re.compile(
    r"\b(?:can|will|do|able to|happy to)\s+sponsor\w*\b.{0,30}\bvisas?\b|"
    r"\bvisa sponsorship\b.{0,20}\b(?:available|offered|provided)|"
    r"\b(?:offer|provide)s?\b.{0,30}\bvisa sponsorship",
    re.I,
)
_NOT_VISAS = re.compile(r"export licen|clearance|may be available", re.I)

_RESTRICTED = re.compile(
    r"must be (?:an? )?(?:u\.?s\.?|united states|us) (?:citizen|person|national)|"
    r"\bcitizenship (?:is |status )?required|\bcitizen and able to obtain|"
    r"\bsecurity clearance\b|\bTS/SCI\b|\bSC\)? clearance\b|\bclearance is required",
    re.I,
)
_OPTIONAL = re.compile(
    r"not required|advantage|preferred|a plus|nice to have|bonus|desirable", re.I
)


@dataclass(frozen=True)
class Signals:
    is_entry_level: bool  # internship, new grad, junior
    visa: str | None  # 'yes' | 'no' | None = the ad doesn't say
    visa_country: str | None  # "We can sponsor visas to Germany" -> 'DE' (elsewhere: no)
    is_restricted: bool  # asks for citizenship or a security clearance


def visa_offer(text: str) -> tuple[str | None, str | None]:
    offer: tuple[str | None, str | None] = (None, None)
    for sentence in _SENTENCE.split(text):
        if "sponsor" not in sentence.lower() or not _VISA.search(sentence):
            continue
        if _NOT_VISAS.search(sentence):
            continue
        if yes := _YES.search(sentence):
            if not _NO.search(sentence):
                return "yes", named_country(sentence[yes.start() : yes.end() + 30], first=True)
        if _NO.search(sentence):
            offer = ("no", None)
    return offer


def is_restricted(text: str) -> bool:
    for m in _RESTRICTED.finditer(text):
        if not _OPTIONAL.search(text[max(0, m.start() - 60) : m.end() + 80]):
            return True
    return False


def read_signals(title: str, text: str) -> Signals:
    return Signals(is_entry_level(title), *visa_offer(text), is_restricted(text))
