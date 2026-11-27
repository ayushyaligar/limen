from pipelines.greenhouse.transform import to_places, to_posting

JOB = {
    "id": 8411651,
    "title": "Senior Software Engineer",
    "location": {"name": "Hybrid"},
    "offices": [{"name": "Dublin, Ireland"}, {"name": "London"}],
    "departments": [{"name": "Engineering"}],
    "absolute_url": "https://example.com/jobs/8411651",
    "content": "&lt;p&gt;Build things.&lt;/p&gt;",
    "first_published": "2026-11-24T15:05:17-05:00",
    "updated_at": "2026-11-25T10:00:00-05:00",
}


def test_posting_fields():
    p = to_posting(JOB)
    assert (p.source, p.source_id, p.department, p.is_tech) == (
        "greenhouse",
        "8411651",
        "Engineering",
        True,
    )
    assert p.description_text == "Build things."
    assert p.first_published_at.utcoffset().total_seconds() == -5 * 3600


def test_hybrid_falls_back_to_offices():
    assert [(p.city, p.country_code) for p in to_places(JOB)] == [
        ("Dublin", "IE"),
        ("London", "GB"),
    ]


def test_unplaceable_job_keeps_one_unknown_row():
    job = {**JOB, "location": {"name": "N/A"}, "offices": []}
    places = to_places(job)
    assert len(places) == 1 and places[0].country_code is None
