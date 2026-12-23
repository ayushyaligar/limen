import pytest

from pipelines.common.geo import country_code, structured_place
from pipelines.common.model import salary_period


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("per-year-salary", "year"),
        ("1 YEAR", "year"),
        ("per-hour-wage", "hour"),
        ("1 MONTH", "month"),
        ("annual", "year"),
        ("NONE", None),
        (None, None),
    ],
)
def test_salary_period(raw, expected):
    assert salary_period(raw) == expected


def test_country_code_accepts_names_and_codes():
    assert [country_code(v) for v in ["Germany", "de", "The Netherlands", "Atlantis", None]] == [
        "DE",
        "DE",
        "NL",
        None,
        None,
    ]


def test_structured_place_canonicalises_city_and_fills_country():
    p = structured_place("Bangalore", None, "Bangalore office")
    assert (p.city, p.country_code) == ("Bengaluru", "IN")
    assert structured_place(None, None, "") is None
