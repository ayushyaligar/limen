from fastapi.testclient import TestClient

from app.main import app
from app.routes.notes import Facts, build_notes, load_facts

BASE = Facts(
    openings=400, entry_level=19, visa_yes=12, visa_no=10, restricted=19,
    biggest_company="Cloudflare", biggest_jobs=75, course_ads=860, site_ads=2120,
    tracked_companies=58, pay_scope="market",
)  # fmt: skip


def notes(**changes):
    return {n.kind: n for n in build_notes(BASE.model_copy(update=changes))}


def test_uk_notes_in_order_of_importance():
    kinds = [n.kind for n in build_notes(BASE)]
    assert kinds == ["courses", "entry_level", "visa", "restricted", "pay", "sample"]
    assert "860 of the 2,120" in notes()["courses"].detail
    assert notes()["visa"].detail.startswith(
        "12 say they can sponsor a visa, 10 say they won’t, and 378"
    )


def test_wording_at_the_edges():
    assert notes(entry_level=0)["entry_level"].title == "No first jobs right now"
    assert "Only 1 of the 400 openings here is for" in notes(entry_level=1)["entry_level"].detail
    assert "entry_level" not in notes(entry_level=80)
    assert notes(visa_yes=0, visa_no=0)["visa"].detail.startswith("None of the ads say")
    assert notes(visa_yes=0)["visa"].detail.startswith("None say they can sponsor")
    assert "1 says it won’t" in notes(visa_no=1)["visa"].detail


def test_notes_only_when_true():
    quiet = notes(course_ads=0, site_ads=0, restricted=2, pay_scope=None)
    assert not {"courses", "restricted", "one_company", "pay"} & quiet.keys()
    assert "one_company" in notes(biggest_jobs=200)
    # No openings at all: nothing to divide by.
    assert list(notes(openings=0, course_ads=0, site_ads=0, pay_scope=None)) == ["sample"]


def test_endpoint():
    app.dependency_overrides[load_facts] = lambda: BASE
    try:
        client = TestClient(app)
        assert client.get("/countries/gb/notes").json()["name"] == "United Kingdom"
        assert client.get("/countries/XX/notes").status_code == 404
    finally:
        app.dependency_overrides.clear()
