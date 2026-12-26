import pytest

from pipelines.common.roles import is_tech_title, role_of


@pytest.mark.parametrize(
    "title",
    [
        "Software Engineer, Backend",
        "Senior Data Scientist",
        "Staff SRE",
        "Machine Learning Engineer",
        "Engineering Manager, Payments",
        "Android Developer",
    ],
)
def test_tech(title):
    assert is_tech_title(title)


@pytest.mark.parametrize(
    "title",
    [
        "Account Executive",
        "Abuse Investigator",
        "Technical Recruiter",
        "Sales Engineer",
        "Product Marketing Manager, AI",
        "Legal Counsel",
    ],
)
def test_not_tech(title):
    assert not is_tech_title(title)


@pytest.mark.parametrize(
    ("title", "role"),
    [
        ("Senior Software Engineer", "software"),
        ("ML Platform Engineer", "machine-learning"),
        ("Site Reliability Engineer", "infrastructure"),
        ("Security Data Analyst", "data-analyst"),
        ("Data Platform Engineer", "data"),
        ("Product Manager, Data Platform", "product"),
        ("Solutions Architect", "solutions"),
    ],
)
def test_role_of(title, role):
    assert role_of(title) == role
