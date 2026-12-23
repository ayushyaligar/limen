import httpx

from pipelines.lever.adapter import fetch_board, to_places, to_posting

JOB = {
    "id": "5f1c-abc",
    "text": "Senior Backend Engineer",
    "categories": {
        "location": "Amsterdam",
        "allLocations": ["Amsterdam", "Berlin, Germany"],
        "team": "Platform",
        "department": "Engineering",
    },
    "country": "NL",
    "workplaceType": "hybrid",
    "createdAt": 1766400000000,
    "hostedUrl": "https://jobs.lever.co/acme/5f1c-abc",
    "descriptionPlain": "Build payments.",
    "lists": [{"text": "You have", "content": "<li>Go</li><li>Postgres</li>"}],
    "additionalPlain": "Visa sponsorship available.",
    "salaryRange": {"min": 70000, "max": 90000, "currency": "EUR", "interval": "per-year-salary"},
}


def test_posting_fields_and_salary():
    p = to_posting(JOB)
    assert (p.source, p.source_id, p.department, p.is_tech) == (
        "lever",
        "5f1c-abc",
        "Engineering",
        True,
    )
    assert (p.salary_min, p.salary_max, p.salary_currency, p.salary_period) == (
        70000,
        90000,
        "EUR",
        "year",
    )
    assert p.salary_source == "posting"
    assert "Go" in p.description_text and "Visa sponsorship" in p.description_text
    assert p.first_published_at.year == 2025


def test_no_salary_leaves_fields_empty():
    p = to_posting({**JOB, "salaryRange": None})
    assert (p.salary_min, p.salary_source) == (None, None)


def test_places_from_all_locations():
    assert [(p.city, p.country_code) for p in to_places(JOB)] == [
        ("Amsterdam", "NL"),
        ("Berlin", "DE"),
    ]


def test_country_field_fills_unplaceable_location():
    job = {**JOB, "categories": {"location": "HQ office", "allLocations": ["HQ office"]}}
    assert [(p.city, p.country_code) for p in to_places(job)] == [(None, "NL")]


def test_fetch_pages_and_falls_back_to_eu_host():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.host, request.url.params["skip"]))
        if request.url.host == "api.lever.co":
            return httpx.Response(404)
        skip = int(request.url.params["skip"])
        page = [{"id": str(i)} for i in range(skip, min(skip + 100, 150))]
        return httpx.Response(200, json=page)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        payload = fetch_board(client, "acme")
    assert payload["host"] == "https://api.eu.lever.co"
    assert len(payload["jobs"]) == 150
    assert calls == [("api.lever.co", "0"), ("api.eu.lever.co", "0"), ("api.eu.lever.co", "100")]


def test_fetch_unknown_board_is_none():
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404))) as client:
        assert fetch_board(client, "nope") is None


def test_empty_global_board_tries_eu_host():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.lever.co":
            return httpx.Response(200, json=[])
        return httpx.Response(200, json=[{"id": "1"}])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        payload = fetch_board(client, "spotify")
    assert payload == {"host": "https://api.eu.lever.co", "jobs": [{"id": "1"}]}


def test_empty_everywhere_is_an_empty_board_not_missing():
    with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[]))) as c:
        assert fetch_board(c, "quiet") == {"host": "https://api.lever.co", "jobs": []}
