"""A regression tree from scratch.

A tree is a list of yes/no questions. To grow one:
    1. Start with all jobs in one group. Its prediction is the group's average.
    2. Try every question ("is it staff?") and keep the one whose two groups are
       the most alike inside, i.e. with the smallest total squared error.
    3. Do the same inside each group, until a limit says stop.

What it can do that the linear model can't: ask different questions in different
groups, so "machine learning" may add more for staff than for interns.
What it costs: every question halves the data below it, so deep groups are small
and their averages are noisy. The two limits (depth, group size) control that.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ml.training.data import Salaries
from ml.training.features import NAMES, feature_matrix
from ml.training.tuning import choose


@dataclass(frozen=True)
class Node:
    value: float  # average of the group, the prediction if we stop here
    size: int
    feature: int = -1  # -1 = a leaf, no question
    threshold: float = 0.0
    no: Node | None = None  # x[feature] <= threshold
    yes: Node | None = None  # x[feature] > threshold


def best_split(X: np.ndarray, y: np.ndarray, min_leaf: int) -> tuple[int, float] | None:
    """The (feature, threshold) that lowers the squared error most, or None.

    Squared error of a group = sum(y^2) - sum(y)^2 / n. The first part is the same
    however we split, so the best split has the largest sum(y)^2 / n over its two
    sides. After sorting by a feature, running totals give that for every possible
    threshold at once instead of one slow pass each.
    """
    n = len(y)
    if n < 2 * min_leaf:
        return None
    y = y - y.mean()  # makes "no split" score exactly 0
    best_score, best = 1e-9, None
    left_n = np.arange(1, n)
    for feature in range(X.shape[1]):
        order = np.argsort(X[:, feature], kind="stable")
        x = X[order, feature]
        if x[0] == x[-1]:
            continue
        left_sum = np.cumsum(y[order])[:-1]
        score = left_sum**2 / left_n + left_sum**2 / (n - left_n)  # the sides sum to 0
        allowed = (x[1:] > x[:-1]) & (left_n >= min_leaf) & (n - left_n >= min_leaf)
        if not allowed.any():
            continue
        i = int(np.argmax(np.where(allowed, score, -np.inf)))
        if score[i] > best_score:
            best_score, best = score[i], (feature, float((x[i] + x[i + 1]) / 2))
    return best


def grow(X: np.ndarray, y: np.ndarray, max_depth: int, min_leaf: int) -> Node:
    split = best_split(X, y, min_leaf) if max_depth > 0 else None
    if split is None:
        return Node(float(y.mean()), len(y))
    feature, threshold = split
    yes = X[:, feature] > threshold
    return Node(
        float(y.mean()),
        len(y),
        feature,
        threshold,
        no=grow(X[~yes], y[~yes], max_depth - 1, min_leaf),
        yes=grow(X[yes], y[yes], max_depth - 1, min_leaf),
    )


def tree_predict(node: Node, X: np.ndarray) -> np.ndarray:
    if node.feature < 0:
        return np.full(len(X), node.value)
    out = np.empty(len(X))
    yes = X[:, node.feature] > node.threshold
    out[yes] = tree_predict(node.yes, X[yes])
    out[~yes] = tree_predict(node.no, X[~yes])
    return out


class DecisionTree:
    """Predicts annual PPP dollars from the job title and country (learns log pay)."""

    # (max_depth, min_leaf)
    CHOICES = tuple((d, m) for d in (2, 3, 4, 6, 8) for m in (5, 15, 40))

    def __init__(self, max_depth: int | None = None, min_leaf: int = 15):
        self.limits = None if max_depth is None else (max_depth, min_leaf)

    def fit(self, train: Salaries) -> DecisionTree:
        X, y = feature_matrix(train), np.log(train.pay)
        self.chosen = self.limits or choose(
            self.CHOICES,
            lambda limits, X_tr, y_tr, X_te: tree_predict(grow(X_tr, y_tr, *limits), X_te),
            X,
            y,
            train.company,
        )
        self.root = grow(X, y, *self.chosen)
        return self

    def predict(self, rows: Salaries) -> np.ndarray:
        return np.exp(tree_predict(self.root, feature_matrix(rows)))

    def describe(self, max_depth: int = 3) -> str:
        """The questions, as indented text."""
        lines: list[str] = []

        def walk(node: Node, answer: str, depth: int) -> None:
            lines.append(f"{'    ' * depth}{answer}${np.exp(node.value):,.0f}  ({node.size} jobs)")
            if node.feature >= 0 and depth < max_depth:
                name = NAMES[node.feature]
                walk(node.yes, f"{name}: ", depth + 1)
                walk(node.no, f"not {name}: ", depth + 1)

        walk(self.root, "all: ", 0)
        return "\n".join(lines)
