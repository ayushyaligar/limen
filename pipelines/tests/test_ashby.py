from pipelines.ashby.adapter import to_places, to_posting

JOB = {
    "id": "9b2e-uuid",
    "title": "Machine Learning Engineer",
    "department": "Engineering",
    "location": "Sydney",
    "address": {"postalAddress": {"addressLocality": "Sydney", "addressCountry": "Australia"}},
    "secondaryLocations": [
        {
            "location": "Auckland",
            "address": {"addressLocality": "Auckland", "addressCountry": "New Zealand"},
        }
    ],
    "workplaceType": "Hybrid",
    "isRemote": True,
    "publishedAt": "2026-12-01T09:30:00.000+00:00",
    "jobUrl": "https://jobs.ashbyhq.com/acme/9b2e-uuid",
    "descriptionPlain": "Train models.",
    "compensation": {
        "summaryComponents": [
            {
                "compensationType": "EquityPercentage",
                "interval": "NONE",
                "minValue": 0.1,
                "maxValue": 0.2,
            },
            {
                "compensationType": "Salary",
                "interval": "1 YEAR",
                "currencyCode": "AUD",
                "minValue": 150000,
                "maxValue": 190000,
            },
        ]
    },
}


def test_posting_fields_and_salary():
    p = to_posting(JOB)
    assert (p.source, p.source_id, p.is_tech) == ("ashby", "9b2e-uuid", True)
    assert (p.salary_min, p.salary_max, p.salary_currency, p.salary_period) == (
        150000,
        190000,
        "AUD",
        "year",
    )
    assert p.first_published_at.month == 12


def test_id_falls_back_to_job_url():
    job = {k: v for k, v in JOB.items() if k != "id"}
    assert to_posting(job).source_id == "9b2e-uuid"


def test_structured_places_with_secondary_locations():
    places = to_places(JOB)
    assert [(p.city, p.country_code, p.is_remote) for p in places] == [
        ("Sydney", "AU", False),  # Hybrid is not remote
        ("Auckland", "NZ", False),
    ]


def test_falls_back_to_parsing_location_text():
    job = {"title": "SRE", "location": "Remote - Germany", "workplaceType": "Remote"}
    assert [(p.city, p.country_code, p.is_remote) for p in to_places(job)] == [(None, "DE", True)]
