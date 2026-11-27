import pytest

from pipelines.common.geo import resolve_location


def cities(raw):
    return [(p.city, p.country_code, p.is_remote) for p in resolve_location(raw)]


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Dublin", [("Dublin", "IE", False)]),
        ("Dublin, Ireland", [("Dublin", "IE", False)]),
        ("Bangalore, India", [("Bengaluru", "IN", False)]),
        ("Toronto, ON, Canada", [("Toronto", "CA", False)]),
        ("Remote - USA", [(None, "US", True)]),
        ("Remote, Canada; Remote, United States", [(None, "CA", True), (None, "US", True)]),
        (
            "Seattle, San Francisco, New York City",
            [
                ("Seattle", "US", False),
                ("San Francisco", "US", False),
                ("New York City", "US", False),
            ],
        ),
        (
            "San Francisco, CA • New York, NY • United States",
            [("San Francisco", "US", False), ("New York City", "US", False), (None, "US", False)],
        ),
        ("Mountain View, California", [("Mountain View", "US", False)]),
        ("Remote", [(None, None, True)]),
    ],
)
def test_resolves(raw, expected):
    assert cities(raw) == expected


@pytest.mark.parametrize("raw", ["Hybrid", "In-Office", "N/A", "", None])
def test_work_modes_have_no_place(raw):
    assert resolve_location(raw) == []
