import gzip
import json

import httpx
import pytest

from pipelines.common.load import read_day
from pipelines.common.pay import extract_pays
from pipelines.reed import adapter
from pipelines.reed.adapter import SOURCE, is_software_title, to_places, to_posting

JOB = {
    "jobId": 51234567,
    "employerId": 987,
    "employerName": "Acme Recruitment",
    "jobTitle": "Graduate Software Engineer",
    "locationName": "Leeds",
    "minimumSalary": 28000.0,
    "maximumSalary": 34000.0,
    "currency": "GBP",
    "date": "19/12/2026",
    "jobDescription": "Join our team...",
    "jobUrl": "https://www.reed.co.uk/jobs/x/51234567",
}


def test_posting():
    p = to_posting(JOB)
    assert (p.source_id, p.is_tech, p.first_published_at.day) == ("51234567", True, 19)
    places = to_places(JOB)
    assert [(pl.city, pl.country_code) for pl in places] == [("Leeds", "GB")]
    pay = extract_pays(p, places, [])
    assert [(x.low, x.high, x.currency, x.period, x.country_code) for x in pay] == [
        (28000, 34000, "GBP", "year", "GB")
    ]


@pytest.mark.parametrize(
    "low, high, kept",
    [
        (30_000, None, (30_000, 30_000)),
        (None, None, (None, None)),
        (1, 60_000, (None, None)),
        (450, 500, (None, None)),  # a day rate
        (40_000, 400_000, (None, None)),
    ],
)
def test_odd_salaries_are_dropped(low, high, kept):
    p = to_posting({**JOB, "minimumSalary": low, "maximumSalary": high})
    assert (p.salary_min, p.salary_max) == kept


@pytest.mark.parametrize(
    "title, expected",
    [
        ("Senior .NET Developer", True),
        ("C# Software Engineer", True),
        ("Data Analyst", True),
        ("Cyber Security Engineer", True),
        ("Maintenance Engineer", False),
        ("Electrical Design Engineer", False),
        ("Business Developer", False),
        ("Software Sales Executive", False),
        ("AI Apprenticeship Coach", False),
    ],
)
def test_software_titles(title, expected):
    assert is_software_title(title) is expected


@pytest.mark.parametrize(
    "change",
    [
        {"jobTitle": "Trainee AI Engineer"},
        {"jobDescription": "No prior experience required. Train online at your own pace"},
        {"jobDescription": "This is a self-funded programme that leads to employment, fees apply."},
        {"employerName": "IT Career Switch"},
    ],
)
def test_courses_sold_as_jobs_are_not_tech_jobs(change):
    assert to_posting(JOB).is_tech
    assert not to_posting({**JOB, **change}).is_tech


def test_fetch_pages_until_a_short_page(monkeypatch):
    monkeypatch.setattr(adapter.time, "sleep", lambda s: None)
    monkeypatch.setattr(adapter, "api_key", lambda: "k")
    skips = []

    def reply(request):
        skip = int(request.url.params["resultsToSkip"])
        skips.append(skip)
        assert request.url.params["keywords"] == "data engineer"
        size = 100 if skip == 0 else 20
        return httpx.Response(200, json={"results": [JOB] * size, "totalResults": 120})

    with httpx.Client(transport=httpx.MockTransport(reply)) as client:
        payload = adapter.fetch_board(client, "data-engineer")
    assert (len(payload["jobs"]), payload["total"], skips) == (120, 120, [0, 100])


def test_overlapping_searches_are_grouped_by_employer(tmp_path):
    other = {**JOB, "jobId": 2, "employerId": 5, "employerName": "Beta"}
    for slug, jobs in {"a": [JOB, other], "b": [JOB]}.items():
        with gzip.open(tmp_path / f"{slug}.json.gz", "wt") as fh:
            json.dump({"jobs": jobs}, fh)
    (tmp_path / "_manifest.json").write_text(json.dumps({"ok": {"a": 2, "b": 1}}))
    found = [(slug, name, len(jobs)) for slug, name, jobs in read_day(SOURCE, tmp_path)]
    assert found == [("987", "Acme Recruitment", 1), ("5", "Beta", 1)]
