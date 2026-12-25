import numpy as np
import pytest

from ml.scratch.boosting import RATE, GradientBoosting, boost
from ml.scratch.tree import tree_predict
from ml.training.data import Salaries, with_enough_data


def test_training_error_keeps_falling():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(300, 3))
    y = np.sin(X[:, 0]) + X[:, 1] * X[:, 2]
    guess, errors = np.full(300, y.mean()), []
    for tree, _ in zip(boost(X, y, depth=2), range(50), strict=False):
        guess += RATE * tree_predict(tree, X)
        errors.append(((y - guess) ** 2).mean())
    assert all(b <= a + 1e-12 for a, b in zip(errors, errors[1:], strict=False))
    assert errors[-1] < 0.6 * errors[0]


def test_matches_lightgbm_on_the_same_settings():
    lightgbm = pytest.importorskip("lightgbm")
    rng = np.random.default_rng(1)
    X = rng.integers(0, 2, size=(400, 5)).astype(float)
    y = X @ [1.0, -0.5, 0.3, 0, 0] + X[:, 0] * X[:, 3] + rng.normal(scale=0.1, size=400)
    ours = np.full(400, y.mean())
    for tree, _ in zip(boost(X, y, depth=1), range(30), strict=False):
        ours += RATE * tree_predict(tree, X)
    params = {
        "objective": "regression", "num_leaves": 2, "learning_rate": RATE,
        "min_data_in_leaf": 15, "min_sum_hessian_in_leaf": 0, "verbose": -1,
    }  # fmt: skip
    theirs = lightgbm.train(params, lightgbm.Dataset(X, y), num_boost_round=30).predict(X)
    np.testing.assert_allclose(ours, theirs, atol=1e-4)


def test_model_learns_dollars():
    titles = np.tile(["Software Engineer", "Staff Software Engineer"], 60)
    pay = np.where(titles == titles[1], 250_000.0, 150_000.0)
    company = np.repeat(list("abcdef"), 20)
    rows = Salaries(company, np.array(["US"] * 120), titles, pay)
    np.testing.assert_allclose(GradientBoosting().fit(rows).predict(rows), pay, rtol=0.01)


def test_thin_countries_are_dropped():
    n = 130
    country = np.array(["US"] * 110 + ["NL"] * 20)
    company = np.array([f"c{i % 12}" for i in range(n)])
    data = Salaries(company, country, np.array(["x"] * n), np.ones(n))
    assert set(with_enough_data(data).country) == {"US"}
