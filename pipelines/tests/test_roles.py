import pytest

from pipelines.common.roles import is_tech_title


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
