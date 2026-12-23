from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes.countries import SummaryData, load_summary_data

FAKE = SummaryData(
    snapshot_at=datetime(2026, 11, 27, 8, 0, tzinfo=UTC),
    tracked_companies=15,
    rows=[
        ("US", 1178, 1150.5, 15, 400, 300),
        ("IN", 232, 225.0, 9, 20, 80),
        ("IE", 99, 80.3, 8, 5, 30),
    ],
)


@pytest.fixture
def client():
    # Swap the DB-reading dependency for fixed data: no database needed.
    app.dependency_overrides[load_summary_data] = lambda: FAKE
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_v1_scope_drops_other_countries_and_fills_missing(client):
    body = client.get("/countries/summary").json()
    codes = [c["code"] for c in body["countries"]]
    assert "IN" not in codes
    assert codes[:2] == ["US", "IE"]  # real data first, ordered by jobs
    assert sorted(codes) == sorted(["US", "CA", "GB", "DE", "NL", "IE", "AU", "SG"])
    nl = next(c for c in body["countries"] if c["code"] == "NL")
    assert nl == {
        "code": "NL",
        "name": "Netherlands",
        "in_v1": True,
        "tech_jobs": 0,
        "demand": 0.0,
        "hiring_companies": 0,
        "remote_jobs": 0,
        "posted_last_30d": 0,
    }
    assert body["tracked_companies"] == 15


def test_all_scope_keeps_everything(client):
    body = client.get("/countries/summary?scope=all").json()
    india = next(c for c in body["countries"] if c["code"] == "IN")
    assert india["name"] == "India" and india["in_v1"] is False
    assert len(body["countries"]) == 3


def test_bad_scope_is_rejected(client):
    assert client.get("/countries/summary?scope=mars").status_code == 422
