import pytest

from pipelines.ppp import parse


def test_parse_skips_years_without_a_value():
    payload = [
        {"page": 1, "pages": 1},
        [
            {"country": {"id": "GB"}, "date": "2026", "value": None},
            {"country": {"id": "GB"}, "date": "2025", "value": 0.701529},
        ],
    ]
    assert parse(payload) == [("GB", 2025, 0.701529)]


def test_parse_rejects_an_error_response():
    with pytest.raises(ValueError):
        parse([{"message": [{"id": "120", "value": "Invalid value"}]}])
