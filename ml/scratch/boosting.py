"""Gradient boosting from scratch: many small trees that fix each other's mistakes.

    1. Start by predicting the average for everyone.
    2. Look at what is left over (actual - predicted) and grow a small tree on that.
    3. Add only a fraction of its answer (the learning rate), then repeat from 2.

"Gradient": for squared error, what is left over is exactly the direction that lowers
the loss fastest, so this is gradient descent again, with trees instead of weights.

Every tree sees every job, so what is learned on US jobs helps in Canada; and a tree of
depth 2 can still say "staff AND machine learning". The danger is not stopping: training
error falls for ever, while error on unseen companies turns back up once the trees start
fitting noise. So the number of trees is chosen on companies held out of the training set.
"""

from __future__ import annotations

from collections.abc import Iterator

import numpy as np

from ml.scratch.tree import Node, grow, tree_predict
from ml.training.data import Salaries
from ml.training.features import feature_matrix
from ml.training.split import company_folds

RATE = 0.1


def boost(X: np.ndarray, y: np.ndarray, depth: int, min_leaf: int = 15) -> Iterator[Node]:
    """An endless supply of trees, each grown on what the earlier ones left over."""
    left_over = y - y.mean()
    while True:
        tree = grow(X, left_over, depth, min_leaf)
        left_over = left_over - RATE * tree_predict(tree, X)
        yield tree


class GradientBoosting:
    """Predicts annual PPP dollars from the job title and country (learns log pay)."""

    DEPTHS = (1, 2, 3)
    MAX_TREES = 200

    def __init__(self, depth: int | None = None, trees: int | None = None):
        self.settings = None if depth is None or trees is None else (depth, trees)

    def fit(self, train: Salaries) -> GradientBoosting:
        X, y = feature_matrix(train), np.log(train.pay)
        self.chosen = self.settings or self._choose(X, y, train.company)
        depth, trees = self.chosen
        self.start = float(y.mean())
        self.trees = [t for t, _ in zip(boost(X, y, depth), range(trees), strict=False)]
        return self

    def _choose(self, X: np.ndarray, y: np.ndarray, company: np.ndarray) -> tuple[int, int]:
        """Best (depth, number of trees). One pass per depth is enough: after each new
        tree we note the held-out error, then pick the count where it was lowest."""
        folds = company_folds(company, k=4)
        error = np.zeros((len(self.DEPTHS), self.MAX_TREES))
        for f in range(4):
            test = folds == f
            for row, depth in enumerate(self.DEPTHS):
                guess = np.full(test.sum(), y[~test].mean())
                stream = boost(X[~test], y[~test], depth)
                for n, tree in zip(range(self.MAX_TREES), stream, strict=False):
                    guess += RATE * tree_predict(tree, X[test])
                    error[row, n] += np.abs(guess - y[test]).sum()
        row, n = np.unravel_index(np.argmin(error), error.shape)
        return self.DEPTHS[row], int(n) + 1

    def predict(self, rows: Salaries) -> np.ndarray:
        X = feature_matrix(rows)
        return np.exp(self.start + RATE * sum(tree_predict(t, X) for t in self.trees))
