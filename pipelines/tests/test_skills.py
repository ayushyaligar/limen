import json

import pytest

from pipelines.common.skills import about_us_lines, dictionary, find_skills
from pipelines.profile_skills import LABELS


def skills(text: str, title: str = "Engineer", company: str = "", about=()) -> set[str]:
    return {m.skill for m in find_skills(title, text, company, about)}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Experience with Python, Java or C++", {"Python", "Java", "C++"}),
        ("Strong JavaScript", {"JavaScript"}),  # not Java
        ("Fluent in C, C++ and C#", {"C", "C++", "C#"}),
        ("React Native apps", {"React Native"}),  # not React
        ("React and React Native", {"React", "React Native"}),
        ("CI/CD with GitHub Actions", {"CI/CD", "GitHub Actions"}),  # not Git
        ("Experience with k8s", {"Kubernetes"}),
        ("Experience with Rust, DuckDB or Arrow", {"Rust", "DuckDB", "Apache Arrow"}),
        ("Knowledge of PostgreSQL", {"PostgreSQL"}),
        ("Experience with relational databases", {"SQL"}),
    ],
)
def test_names(text, expected):
    assert skills(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "Build our Go-to-market plan",
        "At Xero we Go Fast and Go Further",
        "We raised a Series C",
        "Present to C-level leaders",
        "Our R&D team",
        "Spring 2027 graduates",
        "You excel at teamwork",
        "Read https://github.com/python/java before you apply",
        "Lead distributed teams across time zones",
    ],
)
def test_ordinary_words_are_not_skills(text):
    assert skills(text) == set()


@pytest.mark.parametrize(
    ("text", "name"),
    [
        ("Backend services in Go", "Go"),
        ("Python or R", "R"),
        ("Java and Spring", "Spring"),
        ("iOS apps in Swift and Kotlin", "Swift"),
    ],
)
def test_the_same_words_beside_programming_words(text, name):
    assert name in skills(text)


def test_own_product_counts_only_when_asked_for():
    pitch = "Customers build on the Databricks Platform"
    assert skills(pitch, company="databricks") == set()
    assert skills("Experience with Databricks", company="databricks") == {"Databricks"}
    assert skills("Databricks certification", company="databricks") == {"Databricks"}
    assert skills("We use Databricks", company="airwallex") == {"Databricks"}


def test_about_us_text_is_dropped_but_repeated_requirements_stay():
    pitch = "Acme is trusted by companies like SAP and Oracle to run their agentic AI at scale."
    stack = "Kafka for our message queue"
    ask = "Strong Python and C++"
    text = f"{pitch}\n{stack}\n{ask}"
    about = about_us_lines([(f"Engineer {team}", text) for team in "ABCD"], "acme")
    assert len(about) == 1
    assert skills(text, company="acme", about=about) == {"Kafka", "Python", "C++"}


def test_repeated_duties_that_speak_to_the_reader_stay():
    duty = (
        "Improve code structure and architecture across your team's remit, releasing and "
        "running large web applications while moving our single codebase to microservices"
    )
    assert about_us_lines([(f"Engineer {team}", duty) for team in "ABCD"], "acme") == frozenset()


def test_colleagues_and_degrees_are_not_skills():
    assert skills("Work with machine learning engineers") == set()
    assert skills("A degree in Statistics or Robotics") == set()
    assert skills("Experience in machine learning") == {"Machine learning"}
    assert "Machine learning" in skills("Ship it", title="Machine Learning Engineer")


def test_each_skill_once_with_the_words_that_show_it():
    [mention] = find_skills("Engineer", "Golang services.\nMore golang")
    assert (mention.skill, mention.words, mention.line) == ("Go", "Golang", "Golang services.")


def test_labels_are_usable():
    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    assert len({(x["source"], x["id"]) for x in labels}) == len(labels) == 100
    assert not [x["title"] for x in labels if set(x["skills"]) & set(x["unsure"])]


def test_dictionary_is_well_formed():
    assert len({s.name for s in dictionary()}) > 200
    assert all(s.category and s.name for s in dictionary())
    # An empty spelling would match everywhere.
    assert not [s.name for s in dictionary() if s.pattern.search(" , ")]
