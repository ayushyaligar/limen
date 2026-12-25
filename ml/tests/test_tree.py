import numpy as np
import pytest

from ml.scratch.tree import DecisionTree, best_split, grow, tree_predict
from ml.training.data import Salaries
from ml.training.tuning import choose


def squared_error(y):
    return ((y - y.mean()) ** 2).sum() if len(y) else 0.0


def test_best_split_agrees_with_trying_everything():
    rng = np.random.default_rng(0)
    for _ in range(20):
        X, y = rng.integers(0, 6, size=(40, 3)).astype(float), rng.normal(size=40)
        feature, threshold = best_split(X, y, min_leaf=4)

        def cost(f, t, X=X, y=y):
            yes = X[:, f] > t
            return squared_error(y[yes]) + squared_error(y[~yes])

        every = [
            cost(f, t)
            for f in range(3)
            for t in np.unique(X[:, f])
            if 4 <= (X[:, f] > t).sum() <= 36
        ]
        assert cost(feature, threshold) == pytest.approx(min(every))


def test_learns_an_interaction():
    """Each feature alone is worthless here; only the combination matters."""
    X = np.array([[0, 0], [0, 1], [1, 0], [1, 1]] * 10 + [[1, 1]], dtype=float)
    y = np.where(X[:, 0] == X[:, 1], 10.0, 20.0)
    tree = grow(X, y, max_depth=2, min_leaf=1)
    assert (tree_predict(tree, X) == y).all()


def test_limits_are_respected():
    rng = np.random.default_rng(0)
    X, y = rng.normal(size=(200, 3)), rng.normal(size=200)

    def leaves(node, depth=0):
        if node.feature < 0:
            return [(node.size, depth)]
        return leaves(node.no, depth + 1) + leaves(node.yes, depth + 1)

    found = leaves(grow(X, y, max_depth=3, min_leaf=20))
    assert sum(size for size, _ in found) == 200
    assert min(size for size, _ in found) >= 20 and max(d for _, d in found) <= 3


def test_nothing_to_split():
    assert best_split(np.zeros((10, 2)), np.arange(10.0), min_leaf=1) is None
    assert best_split(np.arange(10.0)[:, None], np.ones(10), min_leaf=1) is None


def test_model_predicts_dollars():
    titles = np.array(["Software Engineer", "Staff Software Engineer"] * 20)
    pay = np.where(titles == titles[1], 250_000.0, 150_000.0)
    rows = Salaries(np.array(["x"] * 40), np.array(["US"] * 40), titles, pay)
    model = DecisionTree(max_depth=2, min_leaf=5).fit(rows)
    np.testing.assert_allclose(model.predict(rows), pay)
    assert "staff: $250,000  (20 jobs)" in model.describe()


def test_choose_picks_the_option_that_predicts_best():
    company = np.repeat(list("abcdef"), 5)
    X, y = np.zeros((30, 1)), np.full(30, 7.0)

    def constant(option, X_train, y_train, X_test):
        return np.full(len(X_test), option)

    assert choose([1.0, 7.0, 9.0], constant, X, y, company) == 7.0
