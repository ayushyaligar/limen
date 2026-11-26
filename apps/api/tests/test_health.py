from fastapi.testclient import TestClient

from app.main import app


def test_health():
    # No `with` block, so lifespan (DB pool) doesn't run: this test needs no database.
    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_cors_allows_any_localhost_port():
    client = TestClient(app)
    for origin in ["http://localhost:3000", "http://localhost:3001"]:
        r = client.get("/health", headers={"Origin": origin})
        assert r.headers["access-control-allow-origin"] == origin


def test_cors_rejects_other_sites():
    client = TestClient(app)
    r = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers
