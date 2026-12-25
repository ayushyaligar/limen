"""Choosing a model's settings without touching the test data."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import TypeVar

import numpy as np

from ml.training.split import company_folds

T = TypeVar("T")


def choose(
    options: Sequence[T],
    fit_predict: Callable[[T, np.ndarray, np.ndarray, np.ndarray], np.ndarray],
    X: np.ndarray,
    y: np.ndarray,
    company: np.ndarray,
    k: int = 4,
) -> T:
    """The option with the smallest error, cross-validated inside the training data
    (split by company again). fit_predict(option, X_train, y_train, X_test) -> y_test.
    Choosing with the outer test fold would be leaking."""
    folds = company_folds(company, k)

    def error(option: T) -> float:
        total = 0.0
        for f in range(k):
            test = folds == f
            guess = fit_predict(option, X[~test], y[~test], X[test])
            total += np.abs(guess - y[test]).sum()
        return total

    return min(options, key=error)
