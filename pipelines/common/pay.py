"""Find every pay range a posting publishes.

Three places, best first; the first one that has anything wins:
    field  the platform's own salary field (Ashby, Lever)
    box    Greenhouse's pay-range box inside the description HTML
    text   a range written in prose ("The base salary range is $120k - $150k")

Numbers are kept as published. Nothing here converts money: ROUGH_USD only
helps guess hour/month/year when the ad doesn't say, and spot typos.
When something is unclear (whose country? which period?) we store NULL or
mark it as inferred rather than guess silently.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass

from pipelines.common.geo import CITIES, COUNTRIES, US_STATES
from pipelines.common.model import Place, Posting


@dataclass(frozen=True)
class Pay:
    low: float
    high: float
    currency: str
    period: str  # 'year' | 'month' | 'day' | 'hour'
    period_is_inferred: bool
    kind: str  # 'base' | 'ote' (on-target earnings: base + commission)
    origin: str  # 'field' | 'box' | 'text'
    country_code: str | None = None
    label: str = ""


@dataclass(frozen=True)
class PayBox:
    """One Greenhouse pay box, still as text."""

    low: str
    high: str
    title: str
    description: str


# One unit in USD, order of magnitude only (see module docstring).
ROUGH_USD = {
    "USD": 1, "EUR": 1.1, "GBP": 1.3, "CAD": 0.72, "AUD": 0.65, "SGD": 0.76, "NZD": 0.6,
    "CHF": 1.2, "PLN": 0.26, "SEK": 0.1, "NOK": 0.1, "DKK": 0.15, "CZK": 0.045, "RON": 0.22,
    "HUF": 0.0028, "INR": 0.012, "JPY": 0.0067, "BRL": 0.18, "MXN": 0.055, "PHP": 0.017,
    "AED": 0.27, "ILS": 0.28, "CNY": 0.14, "KRW": 0.0007, "COP": 0.00025,
}  # fmt: skip
SYMBOLS = {
    "€": "EUR", "£": "GBP", "₹": "INR", "zł": "PLN", "CA$": "CAD", "C$": "CAD", "A$": "AUD",
    "AU$": "AUD", "S$": "SGD", "US$": "USD", "R$": "BRL",
}  # fmt: skip
CURRENCY_OF = {
    "US": "USD", "GB": "GBP", "CA": "CAD", "AU": "AUD", "SG": "SGD", "NZ": "NZD", "CH": "CHF",
    "PL": "PLN", "SE": "SEK", "NO": "NOK", "DK": "DKK", "CZ": "CZK", "RO": "RON", "HU": "HUF",
    "IN": "INR", "JP": "JPY", "BR": "BRL", "MX": "MXN", "PH": "PHP", "AE": "AED", "IL": "ILS",
    "CN": "CNY", "KR": "KRW", "CO": "COP",
    **dict.fromkeys(
        ("DE", "NL", "IE", "FR", "ES", "PT", "IT", "AT", "BE", "FI", "GR", "EE", "LV", "LT", "LU"),
        "EUR",
    ),
}  # fmt: skip
DOLLAR_COUNTRIES = {"US", "CA", "AU", "SG", "NZ"}


# ------------------------------------------------------------------ numbers


def to_number(raw: str) -> float | None:
    """'120,000' '€25.000' '62,400.00' '9,99' '120k' -> float. Three digits after the
    last separator are thousands; one or two are decimals."""
    s = re.sub(r"\s", "", raw)
    k = bool(re.search(r"\d[kK]$", s))  # not just "ends in K": NOK and SEK do too
    s = re.sub(r"[^\d.,]", "", s).strip(".,")
    if not s:
        return None
    if m := re.fullmatch(r"([\d.,]*\d)[.,](\d{1,2})", s):
        value = float(re.sub(r"[.,]", "", m[1]) + "." + m[2])
    else:
        value = float(re.sub(r"[.,]", "", s))
    return value * 1000 if k else value


# ------------------------------------------------------- period, kind, country


def stated_period(text: str) -> str | None:
    t = text.lower()
    if re.search(r"hourly|per hour|/ ?h(ou)?r|an hour", t):
        return "hour"
    if re.search(r"monthly|per month|/ ?month|a month", t):
        return "month"
    if re.search(r"annual|per year|/ ?year|a year|yearly|per annum", t):
        return "year"
    return None


def settle_period(
    low: float, high: float, currency: str, stated: str | None
) -> tuple[float, float, str, bool] | None:
    """(low, high, period, inferred), or None if the numbers can't be real pay.

    The size of the number has the last word: "annual ... $60" is an hourly rate
    beside an unrelated "annual bonus". And "200 - 330" a year (or an "hourly"
    170-255 nobody called hourly) is a range typed in thousands.
    """
    usd = high * ROUGH_USD.get(currency, 1)
    if usd < 5 or low <= 0 or low > high:
        return None  # placeholders such as $0.01
    if stated == "hour" and usd < 400:
        return low, high, "hour", False
    if stated == "month" and 400 <= usd < 60_000:
        return low, high, "month", False
    if usd < 1_000 and (stated == "year" and usd >= 100 or usd > 150):
        return low * 1000, high * 1000, "year", stated != "year"
    if usd < 400:
        return low, high, "hour", True
    if usd < 13_000:
        return low, high, "month", True
    if usd > 2_000_000:
        return None
    return low, high, "year", stated != "year"


def pay_kind(before: str, after: str = "") -> str:
    """Base or on-target: whichever the text mentions last before the numbers."""
    if re.match(r"[\s.]*(?:[A-Z]{3}\s*)?(?:OTE\b|on[- ]target)", after):
        return "ote"
    # "On-Target Earnings (Base Salary + Variable)" is still on-target.
    words = re.findall(r"\bOTE\b|on[- ]target|\bbase\b", re.sub(r"\([^)]*\)", " ", before), re.I)
    return "ote" if words and words[-1].lower() != "base" else "base"


def is_extra(label: str) -> bool:
    """Is this range only the variable part? "Target Variable range" sits beside the
    salary range on some ads, and would look like a very low salary."""
    near = re.sub(r"\([^)]*\)", " ", label)[-70:]
    extra = r"\bvariable (?:range|pay|compensation)|commission target|incentive compensation"
    return bool(re.search(extra, near, re.I)) and not re.search(r"\bsalary\b|\bbase\b", near, re.I)


_NAMED = {
    **{k: v for k, v in COUNTRIES.items() if len(k) >= 4 and k != "america"},
    **{k: c for k, (_, c) in CITIES.items() if len(k) >= 4},
    **dict.fromkeys(US_STATES, "US"),
    "uk": "GB",
    "usa": "US",
    "nyc": "US",
}
_NAME_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in sorted(_NAMED, key=len, reverse=True)) + r")\b", re.I
)


def named_country(text: str, first: bool = False) -> str | None:
    """The last (or first) country, known city or US state mentioned."""
    names = _NAME_RE.findall(text)
    return _NAMED[names[0 if first else -1].lower()] if names else None


def pay_country(currency: str, countries: set[str], label: str) -> str | None:
    """Which of the posting's countries this range is for.

    Named in the label -> that one, if the posting lists it and the currency fits.
    Not named -> the only listed country using that currency. Otherwise unknown: a
    EUR range on a Berlin + Dublin job isn't evidence about either.
    """
    fits = {c for c in countries if CURRENCY_OF.get(c) == currency}
    if named := named_country(label):
        return named if named in fits else None
    return next(iter(fits)) if len(fits) == 1 else None


# -------------------------------------------------------------- the three places


def greenhouse_boxes(content: str | None) -> list[PayBox]:
    """<div class="pay-input"> description, title, <span>min</span>—<span>max CUR</span>."""
    boxes = []
    for chunk in html.unescape(content or "").split('class="pay-input"')[1:]:
        m = re.search(
            r'class="pay-range"><span>(.*?)</span><span class="divider">.*?</span>'
            r"<span>(.*?)</span>",
            chunk,
            re.S,
        )
        if not m:
            continue
        head = chunk[: m.start()]
        title = re.search(r'class="title">(.*?)</div>', head, re.S)
        body = head[: title.start()] if title else head
        clean = [
            " ".join(html.unescape(re.sub(r"<[^>]+>", " ", t)).split())
            for t in (title[1] if title else "", body.partition(">")[2])
        ]
        boxes.append(PayBox(html.unescape(m[1]), html.unescape(m[2]), *clean))
    return boxes


def _box_pays(boxes: list[PayBox], countries: set[str]) -> list[Pay]:
    pays = []
    for box in boxes:
        code = re.search(r"([A-Z]{3})\s*$", box.high)
        low, high = to_number(box.low), to_number(box.high)
        if not code or low is None or high is None:
            continue
        if is_extra(box.title or box.description):
            continue
        near = box.description[-200:]
        settled = settle_period(low, high, code[1], stated_period(box.title) or stated_period(near))
        if settled is None:
            continue
        low, high, period, inferred = settled
        # The title decides; the text above it only when the title says nothing.
        says_kind = re.search(r"\bOTE\b|on[- ]target|\bbase\b", box.title, re.I)
        kind = pay_kind(box.title if says_kind else near)
        country = pay_country(code[1], countries, box.title)
        pays.append(
            Pay(low, high, code[1], period, inferred, kind, "box", country, box.title[:200])
        )
    return pays


_CODES = "|".join(ROUGH_USD)
_CUR = rf"(?:CA\$|C\$|AU?\$|S\$|US\$|R\$|[$€£₹]|(?:{_CODES})\b)"
_AMT = r"\d{1,3}(?:[ ,.]\d{3})+(?:[.,]\d{2})?|\d+(?:[.,]\d{1,2})?\s?[kK]\b|\d{2,7}(?:[.,]\d{2})?"
# After an amount: not cut mid-number, not "$100k+", "$5M", "20%".
_END = r"(?![\d.,]*\d|\+|\s?(?:[MB]\b|[mb]illion|%))"
_RANGE = re.compile(
    rf"(?P<c1>{_CUR})?\s?(?P<c1b>{_CUR})?\s?(?P<a>{_AMT})\s?(?P<c2>{_CUR}|zł)?(?:/\w+)?"
    rf"\s*(?:-|–|—|to|and)\s*"
    rf"(?P<c3>{_CUR})?\s?(?P<c3b>{_CUR})?\s?(?P<b>{_AMT}){_END}\s?(?P<c4>{_CUR}|zł)?"
)
# A lone figure counts only when a period follows directly: "$60 per hour".
_SINGLE = re.compile(
    rf"(?P<c1>{_CUR})\s?(?P<a>{_AMT}){_END}\s?(?P<c2>{_CUR})?"
    r"(?=\s*(?:gross\s*)?(?:/|per |an? |monthly|hourly|annually)\s*(?:hour|hr|month|year|annum)?)"
)
_PAY_WORDS = re.compile(
    r"salar|compensation|base pay|pay (?:range|rate)|earnings|\bOTE\b|hourly|gehalt|💰|gross", re.I
)
_NOT_PAY = re.compile(r"\bARR\b|\bACV\b|revenue|quota|deal|raised|funding|budget|valuation", re.I)
_PERK = re.compile(r"allowance|stipend|reimburs|credit|learning|relocation|bonus|benefit", re.I)


def _currency(marks: list[str], countries: set[str], label: str) -> str:
    for mark in marks:
        if mark in ROUGH_USD:
            return mark
    for mark in marks:
        if mark in SYMBOLS:
            return SYMBOLS[mark]
    # A bare "$": the country named beside it, else the only dollar country listed.
    named = named_country(label)
    if named in DOLLAR_COUNTRIES:
        return CURRENCY_OF[named]
    listed = countries & DOLLAR_COUNTRIES
    return CURRENCY_OF[next(iter(listed))] if len(listed) == 1 else "USD"


def _text_pays(text: str, countries: set[str]) -> list[Pay]:
    if not _PAY_WORDS.search(text):
        return []
    pays = _scan(text, countries, _RANGE)
    return pays or _scan(text, countries, _SINGLE)


def _scan(text: str, countries: set[str], pattern: re.Pattern) -> list[Pay]:
    single = pattern is _SINGLE
    pays = []
    previous_end = 0
    for m in pattern.finditer(text):
        groups = m.groupdict()
        marks = [groups[g] for g in ("c4", "c3b", "c3", "c2", "c1b", "c1") if groups.get(g)]
        if not marks:
            continue
        before = text[max(0, m.start() - (90 if single else 220)) : m.start()]
        after = text[m.end() : m.end() + 40]
        if not _PAY_WORDS.search(before + after) or _NOT_PAY.search(before[-60:] + after):
            continue
        if single and _PERK.search(before + after):
            continue
        # The label is what introduces THIS range, not the tail of the previous one.
        label = " ".join(text[max(previous_end, m.start() - 160) : m.start()].split())
        currency = _currency(marks, countries, label)
        low, high = to_number(m["a"]), to_number(m["a" if single else "b"])
        if not low or not high:
            continue
        if not single and re.search(r"[kK]$", m["b"].strip()) and low < 1000:
            low *= 1000  # "$120 - 150k"
        if high > 6 * low:
            continue
        settled = settle_period(low, high, currency, stated_period(label[-90:] + after[:25]))
        if settled is None:
            continue
        low, high, period, inferred = settled
        if is_extra(label):
            previous_end = m.end()
            continue
        if single and (period, inferred) == ("month", True):
            continue
        previous_end = m.end()
        kind = pay_kind(label, after)
        country = pay_country(currency, countries, label)
        pays.append(Pay(low, high, currency, period, inferred, kind, "text", country, label[-200:]))
    return pays


def _field_pays(p: Posting, countries: set[str]) -> list[Pay]:
    low = p.salary_min if p.salary_min is not None else p.salary_max
    high = p.salary_max if p.salary_max is not None else p.salary_min
    if low is None or high is None or not p.salary_currency:
        return []
    settled = settle_period(low, high, p.salary_currency, p.salary_period)
    if settled is None:
        return []
    low, high, period, inferred = settled
    country = pay_country(p.salary_currency, countries, "")
    return [Pay(low, high, p.salary_currency, period, inferred, "base", "field", country)]


def extract_pays(posting: Posting, places: list[Place], boxes: list[PayBox]) -> list[Pay]:
    countries = {p.country_code for p in places if p.country_code}
    pays = (
        _field_pays(posting, countries)
        or _box_pays(boxes, countries)
        or _text_pays(posting.description_text, countries)
    )
    return list(dict.fromkeys(pays))  # ads sometimes repeat a range word for word
