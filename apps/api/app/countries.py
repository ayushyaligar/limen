"""Country reference data the API needs before a `countries` table exists."""

# v1 scope, decided 27 Nov 2026. Other countries stay in the DB and the API.
V1_COUNTRIES: dict[str, str] = {
    "US": "United States",
    "CA": "Canada",
    "GB": "United Kingdom",
    "DE": "Germany",
    "NL": "Netherlands",
    "IE": "Ireland",
    "AU": "Australia",
    "SG": "Singapore",
}

OTHER_NAMES: dict[str, str] = {
    "IN": "India",
    "NZ": "New Zealand",
    "FR": "France",
    "ES": "Spain",
    "PT": "Portugal",
    "PL": "Poland",
    "IT": "Italy",
    "JP": "Japan",
    "KR": "South Korea",
    "MX": "Mexico",
    "BR": "Brazil",
    "IL": "Israel",
    "CH": "Switzerland",
    "SE": "Sweden",
    "AT": "Austria",
    "BE": "Belgium",
    "DK": "Denmark",
    "AE": "United Arab Emirates",
    "CN": "China",
    "HK": "Hong Kong",
    "RO": "Romania",
    "RS": "Serbia",
    "CZ": "Czechia",
    "AR": "Argentina",
    "CO": "Colombia",
    "PH": "Philippines",
    "ID": "Indonesia",
    "GR": "Greece",
    "CR": "Costa Rica",
    "LU": "Luxembourg",
    "NO": "Norway",
    "FI": "Finland",
}


def country_name(code: str) -> str:
    return V1_COUNTRIES.get(code) or OTHER_NAMES.get(code) or code
