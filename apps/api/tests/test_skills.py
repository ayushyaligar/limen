import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routes.skills import Ad, SkillData, load_skill_data

DICTIONARY = {
    "Python": ("Languages", False),
    "Java": ("Languages", False),
    "Go": ("Languages", False),
    "Docker": ("Cloud and DevOps", False),
    "AWS": ("Cloud and DevOps", False),
    "Celonis": ("Data", False),
    "Distributed systems": ("Software engineering", True),
}


def ad(company: int, *requirements: str, topics=(), experience: str | None = "entry") -> Ad:
    groups = tuple(frozenset(r.split("|")) for r in requirements)
    skills = frozenset(topics).union(*groups)
    return Ad(company, f"Company {company}", "Engineer", None, skills, experience, groups)


@pytest.fixture
def get():
    def make(ads, url):
        app.dependency_overrides[load_skill_data] = lambda: SkillData(ads, DICTIONARY)
        return TestClient(app).get(url).json()

    yield make
    app.dependency_overrides.clear()


def test_one_of_a_list_is_enough(get):
    body = get([ad(1, "Python|Java|Go")], "/skills/gap?have=Python")
    assert (body["matches"], body["next"]) == (1, None)


def test_half_the_requirements_is_a_match(get):
    ads = [ad(1, "Python", "Docker"), ad(2, "Python", "Docker", "AWS")]
    assert get(ads, "/skills/gap?have=Python")["matches"] == 1


def test_next_step_is_the_skill_that_opens_most_jobs(get):
    ads = [ad(c, "Python", "Docker", "AWS") for c in (1, 2, 3)] + [ad(4, "AWS")]
    body = get(ads, "/skills/gap?have=Python")
    assert (body["next"]["name"], body["next"]["opens"]) == ("AWS", 4)
    assert len(body["next"]["examples"]) == 3
    assert [s["name"] for s in body["suggestions"]] == ["AWS", "Docker"]


def test_a_job_one_skill_cannot_open_is_not_promised(get):
    ads = [ad(c, "Python", "Docker", "AWS", "Java", "Go") for c in (1, 2, 3)]
    body = get(ads, "/skills/gap")
    assert (body["matches"], body["next"]) == (0, None)
    assert body["suggestions"][0]["asked_by"] == 3


def test_topics_and_one_company_tools_are_never_the_next_step(get):
    ads = [ad(1, "Celonis", topics=("Distributed systems",)) for _ in range(9)]
    ads += [ad(2), ad(3)]
    body = get(ads, "/skills/gap")
    assert (body["next"], body["suggestions"]) == (None, [])


def test_unknown_and_repeated_skills(get):
    body = get([ad(1, "Python")], "/skills/gap?have=Python&have=Python&have=Fortran")
    assert (body["have"], body["unknown"]) == (["Python"], ["Fortran"])


def test_pieces_split_tools_and_topics(get):
    ads = [ad(1, "Python", topics=("Distributed systems",)), ad(2, "Python|Go")]
    body = get(ads, "/skills")
    assert [(p["name"], p["asked_by"], p["share"]) for p in body["tools"]] == [
        ("Python", 2, 1.0),
        ("Go", 1, 0.5),
    ]
    assert [p["name"] for p in body["topics"]] == ["Distributed systems"]
    assert (body["ads"], body["companies"]) == (2, 2)


def test_no_ads(get):
    assert get([], "/skills")["tools"] == []
    assert get([], "/skills/gap")["matches"] == 0


def test_headline_skips_a_skill_only_one_company_really_wants(get):
    ads = [ad(1, "Java")] * 6 + [ad(2, "Java"), ad(3, "Java")]
    ads += [ad(c, "AWS") for c in (4, 5, 6)]
    body = get(ads, "/skills/gap")
    assert [(s["name"], s["opens"], s["mostly"]) for s in body["suggestions"]] == [
        ("Java", 8, "Company 1"),
        ("AWS", 3, None),
    ]
    assert body["next"]["name"] == "AWS"


def test_entry_level_first_and_each_level_includes_the_one_before(get):
    ads = [
        ad(1, "Python"),
        ad(2, "Java", experience="early"),
        ad(3, "Go", experience="experienced"),
        ad(4, "AWS", experience=None),
    ]
    seen = {
        level: get(ads, f"/skills/gap{level}")["ads"]
        for level in ("", "?level=entry", "?level=early", "?level=all")
    }
    assert list(seen.values()) == [1, 1, 2, 4]
    body = get(ads, "/skills/gap")
    assert body["levels"] == {"entry": 1, "early": 2, "all": 4}
    assert body["few_jobs"] is True


def test_topics_are_reported_and_drop_out_of_the_next_step_once_known(get):
    ads = [ad(c, "Docker", topics=("Distributed systems",)) for c in (1, 2, 3)]
    body = get(ads, "/skills/gap")
    assert body["topics"] == [{"name": "Distributed systems", "asked_by": 3, "share": 1.0}]
    assert body["next"]["topics"] == ["Distributed systems"]
    body = get(ads, "/skills/gap?have=Distributed systems")
    assert (body["matches"], body["next"]["topics"]) == (0, [])


def test_one_company_country_still_gets_advice(get):
    assert get([ad(1, "Python")], "/skills/gap")["next"]["name"] == "Python"
