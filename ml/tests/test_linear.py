import numpy as np
import pytest

from ml.scratch.linear import LinearRegression, gradient_descent
from ml.training.data import Salaries
from ml.training.evaluate import improvement_range
from ml.training.features import NAMES, feature_matrix, fields, level


@pytest.mark.parametrize(
    "title, expected",
    [
        ("Software Engineer", "mid"),
        ("Sr. Staff Security Software Engineer", "principal"),
        ("Staff Software Engineer, Growth", "staff"),
        ("Senior Product Manager", "senior"),  # manages a product, not people
        ("Product Manager, GTM AI Systems", "mid"),
        ("Senior Engineering Manager, Storage", "manager"),
        ("PhD Intern, Data Science (2027)", "intern"),
        ("Internal Tools Engineer", "mid"),
        ("Forward Deployed Software Engineer, New Grad", "new grad"),
        ("Head of Engineering", "director"),
    ],
)
def test_level(title, expected):
    assert level(title) == expected


def test_fields_can_overlap():
    assert fields("Senior Machine Learning Platform Engineer") == {
        "machine learning",
        "infrastructure",
    }
    assert fields("Software Engineer") == set()


def test_feature_matrix():
    rows = Salaries(
        np.array(["x", "x"]), np.array(["US", "CA"]),
        np.array(["Software Engineer", "Senior Security Engineer"]), np.array([1.0, 1.0]),
    )  # fmt: skip
    X = feature_matrix(rows)
    assert X[0].sum() == 0  # a mid-level US job is the starting point
    assert {NAMES[i] for i in np.flatnonzero(X[1])} == {"senior", "security", "CA"}


def random_problem():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(200, 4))
    return X, X @ [1.0, -2.0, 0.5, 0.0] + 3 + rng.normal(scale=0.1, size=200)


def test_gradient_descent_matches_the_exact_solution():
    X, y = random_problem()
    w, b = gradient_descent(X, y)
    exact, *_ = np.linalg.lstsq(np.column_stack([X, np.ones(len(X))]), y, rcond=None)
    np.testing.assert_allclose([*w, b], exact, atol=1e-5)


def test_ridge_matches_the_exact_solution():
    X, y = random_problem()
    X = X - X.mean(axis=0)
    w, _ = gradient_descent(X, y, l2=0.5)
    exact = np.linalg.solve(X.T @ X / len(X) + 0.5 * np.eye(4), X.T @ (y - y.mean()) / len(X))
    np.testing.assert_allclose(w, exact, atol=1e-5)


def test_recovers_percentages():
    """Pay built from known multipliers: the model should find them again."""
    titles = np.array(["Software Engineer", "Senior Software Engineer"] * 40)
    country = np.array(["US"] * 40 + ["CA"] * 40)
    pay = 100_000 * np.where(titles == titles[1], 1.5, 1) * np.where(country == "CA", 0.6, 1)
    model = LinearRegression(l2=0.0).fit(
        Salaries(np.array(["x"] * 80), country, titles, pay.astype(float))
    )
    effects = model.effects()
    assert effects["senior"] == pytest.approx(1.5, abs=1e-3)
    assert effects["CA"] == pytest.approx(0.6, abs=1e-3)


def test_improvement_range():
    company = np.repeat(["a", "b", "c", "d"], 10)
    before = np.full(40, 100.0)
    assert improvement_range(company, before, before - 10) == (10.0, 10.0)
    one_company_only = before - np.where(company == "a", 40.0, -5.0)
    low, high = improvement_range(company, before, one_company_only)
    assert low < 0 < high
