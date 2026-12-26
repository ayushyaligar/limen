"""Facts in a job ad that decide whether an international student can take the job.

Only what the ad itself says. Most ads say nothing about visas, and "not mentioned" is
kept apart from "no": this is about job ads, not immigration rules (those come in
Phase 5, from official sources).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from pipelines.common.pay import named_country
from pipelines.common.roles import is_above_entry, is_entry_level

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


_WORDS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
# "5+ years", "2-4 years", "at least three years". The first number is the least they accept.
_YEARS = re.compile(
    rf"\b(\d{{1,2}}|{'|'.join(_WORDS)})\s*(?:\+|plus|or more)?\s*"
    r"(?:(?:-|\u2013|\u2014|to)\s*\d{1,2}\s*\+?\s*)?(?:or more )?(?:years?|yrs?)\b"
    r"(?!.{0,12}\b(?:ago|old)\b)",
    re.I,
)
_ABOUT_EXPERIENCE = re.compile(
    r"experien|background|track record|hands-on|working|engineering|develop|industry", re.I
)


@dataclass(frozen=True)
class Signals:
    # 'entry' = an internship, new grad or junior title, or at most 1 year asked for;
    # 'early' = up to 2 years; 'experienced'; None = the ad doesn't say
    experience: str | None
    is_entry_level: bool  # experience == 'entry'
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


def years_asked(text: str) -> int | None:
    """The most years any line asks for: "5+ years coding, 1+ with Python" means 5."""
    found = [
        _WORDS.get(m[1].lower()) or int(m[1])
        for line in text.split("\n")
        if _ABOUT_EXPERIENCE.search(line)
        for m in _YEARS.finditer(line)
    ]
    return max((years for years in found if years <= 20), default=None)


def experience(title: str, text: str) -> str | None:
    if is_entry_level(title):
        return "entry"
    if is_above_entry(title):
        return "experienced"
    years = years_asked(text)
    if years is None:
        return None
    return "entry" if years <= 1 else "early" if years <= 2 else "experienced"


def read_signals(title: str, text: str) -> Signals:
    level = experience(title, text)
    return Signals(level, level == "entry", *visa_offer(text), is_restricted(text))
