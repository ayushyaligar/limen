"""Resolve messy location strings into (city, country_code, is_remote).

v1 is a hand-built lookup: transparent, testable, and easy to extend when a
new spelling shows up. Anything we can't place gets country_code=None rather
than a guess.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# alias -> ISO 3166-1 alpha-2
COUNTRIES: dict[str, str] = {
    "united states": "US",
    "united states of america": "US",
    "usa": "US",
    "us": "US",
    "u.s.": "US",
    "u.s.a.": "US",
    "america": "US",
    "canada": "CA",
    "united kingdom": "GB",
    "uk": "GB",
    "u.k.": "GB",
    "england": "GB",
    "scotland": "GB",
    "great britain": "GB",
    "gb": "GB",
    "germany": "DE",
    "deutschland": "DE",
    "netherlands": "NL",
    "the netherlands": "NL",
    "nederland": "NL",
    "taiwan": "TW",
    "estonia": "EE",
    "latvia": "LV",
    "lithuania": "LT",
    "hungary": "HU",
    "south africa": "ZA",
    "kosovo": "XK",
    "saudi arabia": "SA",
    "ksa": "SA",
    "au": "AU",
    "nsw": "AU",
    "new south wales": "AU",
    "qld": "AU",
    "queensland": "AU",
    "holland": "NL",
    "ireland": "IE",
    "australia": "AU",
    "singapore": "SG",
    "india": "IN",
    "new zealand": "NZ",
    "france": "FR",
    "spain": "ES",
    "italy": "IT",
    "portugal": "PT",
    "poland": "PL",
    "sweden": "SE",
    "switzerland": "CH",
    "austria": "AT",
    "belgium": "BE",
    "denmark": "DK",
    "japan": "JP",
    "south korea": "KR",
    "korea": "KR",
    "mexico": "MX",
    "brazil": "BR",
    "israel": "IL",
    "china": "CN",
    "hong kong": "HK",
    "uae": "AE",
    "united arab emirates": "AE",
    "argentina": "AR",
    "colombia": "CO",
    "czech republic": "CZ",
    "czechia": "CZ",
    "serbia": "RS",
    "costa rica": "CR",
    "greece": "GR",
    "luxembourg": "LU",
    "norway": "NO",
    "finland": "FI",
    "romania": "RO",
    "philippines": "PH",
    "indonesia": "ID",
}

US_STATES = {
    "alabama",
    "alaska",
    "arizona",
    "arkansas",
    "california",
    "colorado",
    "connecticut",
    "delaware",
    "florida",
    "georgia",
    "hawaii",
    "idaho",
    "illinois",
    "indiana",
    "iowa",
    "kansas",
    "kentucky",
    "louisiana",
    "maine",
    "maryland",
    "massachusetts",
    "michigan",
    "minnesota",
    "mississippi",
    "missouri",
    "montana",
    "nebraska",
    "nevada",
    "new hampshire",
    "new jersey",
    "new mexico",
    "north carolina",
    "north dakota",
    "ohio",
    "oklahoma",
    "oregon",
    "pennsylvania",
    "rhode island",
    "south carolina",
    "south dakota",
    "tennessee",
    "texas",
    "utah",
    "vermont",
    "virginia",
    "washington",
    "west virginia",
    "wisconsin",
    "wyoming",
}

# alias -> (canonical city, country). Only unambiguous names: no "Cambridge".
CITIES: dict[str, tuple[str, str]] = {}


def _add(country: str, canonical: str, *aliases: str) -> None:
    for name in (canonical, *aliases):
        CITIES[name.lower()] = (canonical, country)


for _c in [
    ("San Francisco", "sf", "san francisco bay area", "bay area"),
    ("New York City", "new york", "nyc", "ny"),
    ("Seattle",),
    ("Mountain View",),
    ("Sunnyvale",),
    ("San Jose",),
    ("Palo Alto",),
    ("Menlo Park",),
    ("Los Angeles",),
    ("Austin",),
    ("Boston",),
    ("Chicago",),
    ("Denver",),
    ("Atlanta",),
    ("Washington, D.C.", "washington dc", "washington d.c.", "washington d.c", "dc"),
    ("Raleigh",),
    ("Pittsburgh",),
    ("Salt Lake City",),
    ("Dallas",),
    ("Miami",),
    ("Phoenix",),
    ("Kirkland",),
    ("Bellevue",),
    ("Redmond",),
    ("San Diego",),
    ("Boulder",),
    ("Portland",),
    ("Philadelphia",),
    ("Herndon",),
    ("Reston",),
    ("Lehi",),
    ("Nashville",),
]:
    _add("US", *_c)
for _c in [
    ("Toronto",),
    ("Vancouver",),
    ("Montreal", "montréal"),
    ("Ottawa",),
    ("Waterloo",),
    ("Calgary",),
]:
    _add("CA", *_c)
for _c in [("London",), ("Edinburgh",), ("Manchester",), ("Bristol",)]:
    _add("GB", *_c)
for _c in [("Berlin",), ("Munich", "münchen"), ("Hamburg",), ("Frankfurt",)]:
    _add("DE", *_c)
_add("NL", "Amsterdam")
_add("IE", "Dublin")
for _c in [("Sydney",), ("Melbourne",), ("Brisbane",)]:
    _add("AU", *_c)
_add("SG", "Singapore")
for _c in [
    ("Bengaluru", "bangalore"),
    ("Gurugram", "gurgaon"),
    ("Hyderabad",),
    ("Pune",),
    ("Mumbai",),
    ("Chennai",),
    ("New Delhi", "delhi"),
    ("Noida",),
]:
    _add("IN", *_c)
_add("NZ", "Auckland")
for _c in [
    ("FR", "Paris"),
    ("ES", "Madrid"),
    ("ES", "Barcelona"),
    ("JP", "Tokyo"),
    ("KR", "Seoul"),
    ("MX", "Mexico City", "ciudad de méxico"),
    ("BR", "São Paulo", "sao paulo"),
    ("IL", "Tel Aviv"),
    ("CH", "Zurich", "zürich"),
    ("SE", "Stockholm"),
    ("PL", "Warsaw"),
    ("PT", "Lisbon"),
    ("DK", "Copenhagen"),
    ("AE", "Dubai"),
    ("RS", "Belgrade"),
    ("RO", "Bucharest"),
]:
    _add(*_c)

REMOTE_WORDS = re.compile(r"\b(remote|distributed|anywhere|work from home|wfh)\b", re.I)
# Strings that describe *how* people work, not *where*.
NO_PLACE = re.compile(
    r"^(hybrid|in[- ]office|on[- ]?site|office|flexible|n/?a|tbd|multiple"
    r"( locations)?|various|global|worldwide)$",
    re.I,
)

_PART_SPLIT = re.compile(r"\s*(?:[•;|]|\s/\s|\sor\s)\s*", re.I)
_TOKEN_SPLIT = re.compile(r"\s*(?:,|\s[-–—]\s|\(|\)|:)\s*")


@dataclass(frozen=True)
class Place:
    raw_part: str
    city: str | None
    country_code: str | None
    is_remote: bool


def _norm(token: str) -> str:
    """Lower-case, squash spaces, drop a trailing office number ("Tel Aviv 1")."""
    text = re.sub(r"\s+", " ", token.strip().strip(".").lower())
    return re.sub(r"\s+\d{1,2}$", "", text)


def _resolve_part(part: str) -> list[Place]:
    remote = bool(REMOTE_WORDS.search(part))
    tokens = [_norm(t) for t in _TOKEN_SPLIT.split(part) if t and t.strip()]
    tokens = [REMOTE_WORDS.sub("", t).strip(" -") for t in tokens]
    tokens = [t for t in tokens if t]

    cities: list[tuple[str, str]] = []
    country: str | None = None
    for t in tokens:
        if t in CITIES and CITIES[t] not in cities:
            cities.append(CITIES[t])
        elif t in COUNTRIES:
            country = country or COUNTRIES[t]
        elif t in US_STATES:
            country = country or "US"

    if cities:
        # A country token wins only if it agrees; "Singapore, Singapore" etc. are fine.
        return [Place(part, city, cc, remote) for city, cc in cities]
    if country:
        return [Place(part, None, country, remote)]
    if remote:
        return [Place(part, None, None, True)]
    return []


def resolve_location(raw: str | None) -> list[Place]:
    """Split a raw location string and resolve each piece. [] = nothing usable."""
    if not raw or NO_PLACE.match(raw.strip()):
        return []
    places: list[Place] = []
    for part in _PART_SPLIT.split(raw.strip()):
        if part and not NO_PLACE.match(part):
            for place in _resolve_part(part):
                if place not in places:
                    places.append(place)
    return places


def country_code(value: str | None) -> str | None:
    """'Germany', 'germany', 'DE' or 'de' -> 'DE'. Unknown -> None (never a guess)."""
    if not value:
        return None
    norm = _norm(value)
    if norm in COUNTRIES:
        return COUNTRIES[norm]
    if len(norm) == 2 and norm.isalpha():
        return norm.upper()
    return None


def structured_place(
    city: str | None, country: str | None, raw: str, is_remote: bool = False
) -> Place | None:
    """Build a Place from fields a source already separates (city, country).

    The city is mapped to our canonical spelling when we know it (Bangalore ->
    Bengaluru), and can fill in a missing country. Returns None if neither
    field tells us anything.
    """
    code = country_code(country)
    known = CITIES.get(_norm(city)) if city else None
    if known:
        name, city_country = known
        return Place(raw, name, code or city_country, is_remote)
    if code:
        return Place(raw, city.strip() if city else None, code, is_remote)
    return None
