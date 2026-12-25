from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes.salaries import SalaryData, load_salary_data

NOW = datetime(2026, 12, 25, tzinfo=UTC)
ROW = ("tracked", "software", "senior", 150, 200, 250, 100, 140, 175, "CAD", 40, 131, 13, NOW)
THIN_ROW = ("tracked", "security", "intern", 50, 60, 70, 35, 42, 49, "CAD", 2, 131, 13, NOW)


@pytest.fixture
def client_with():
    def make(data):
        app.dependency_overrides[load_salary_data] = lambda: data
        return TestClient(app)

    yield make
    app.dependency_overrides.clear()


def test_estimates(client_with):
    body = client_with(SalaryData(known=131, rows=[ROW, THIN_ROW])).get("/salaries/ca").json()
    assert (body["code"], body["status"], body["currency"]) == ("CA", "ok", "CAD")
    assert body["based_on"] == [{"scope": "tracked", "jobs": 131, "companies": 13}]
    assert body["estimates"][0]["local"] == {"p25": 100, "p50": 140, "p75": 175}
    assert [e["thin"] for e in body["estimates"]] == [False, True]


def test_not_enough_data(client_with):
    body = client_with(SalaryData(known=9, rows=[])).get("/salaries/NL").json()
    assert (body["status"], body["known_salaries"], body["estimates"]) == ("not_enough_data", 9, [])


def test_unknown_country(client_with):
    assert client_with(SalaryData(known=0, rows=[])).get("/salaries/XX").status_code == 404
