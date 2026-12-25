"""Linear regression from scratch: gradient descent in NumPy.

The model    log(pay) = bias + w1*x1 + w2*x2 + ...
Why the log  Adding in log space is multiplying in dollars, so a weight of 0.2
             for "senior" means "x e^0.2 = +22%" in every country, rather than the
             same number of dollars everywhere.
The loss     mean squared error + l2 * (sum of squared weights)
             The second part (ridge) pulls weights towards 0 unless the data
             insists, which stops rare features from learning noise.
Learning     The gradient says which way the loss goes up. Step the other way, repeat.
"""

from __future__ import annotations

import numpy as np

from ml.training.data import Salaries
from ml.training.features import NAMES, feature_matrix
from ml.training.split import company_folds


def gradient_descent(
    X: np.ndarray, y: np.ndarray, l2: float = 0.0, rate: float = 0.1, steps: int = 5_000
) -> tuple[np.ndarray, float]:
    """Weights and bias minimising mean((Xw + b - y)^2) + l2 * sum(w^2)."""
    n, d = X.shape
    w, b = np.zeros(d), float(y.mean())
    for _ in range(steps):
        error = X @ w + b - y  # how far off each job is
        grad_w = 2 / n * (X.T @ error) + 2 * l2 * w
        grad_b = 2 * error.mean()
        w -= rate * grad_w
        b -= rate * grad_b
        if max(np.abs(grad_w).max(), abs(grad_b)) < 1e-7:
            break  # flat ground: nothing left to gain
    return w, b


class LinearRegression:
    """Predicts annual PPP dollars from the job title and country."""

    CHOICES = (0.0, 0.01, 0.03, 0.1, 0.3)

    def __init__(self, l2: float | None = None):
        self.l2 = l2  # None = choose it from the training data

    def fit(self, train: Salaries) -> LinearRegression:
        X, y = feature_matrix(train), np.log(train.pay)
        self.chosen_l2 = self._choose_l2(X, y, train.company) if self.l2 is None else self.l2
        self._fit(X, y, self.chosen_l2)
        return self

    def _fit(self, X: np.ndarray, y: np.ndarray, l2: float) -> None:
        # Same scale for every column. Otherwise a rare feature gets tiny gradients and
        # learns slowly, and ridge punishes it differently from a common one.
        self.mean, self.std = X.mean(axis=0), X.std(axis=0)
        self.std[self.std == 0] = 1.0  # a feature nobody has in this training set
        self.w, self.b = gradient_descent((X - self.mean) / self.std, y, l2)

    def _choose_l2(self, X: np.ndarray, y: np.ndarray, company: np.ndarray) -> float:
        """Cross-validate inside the training data only. Choosing with the test fold
        would be leaking again."""
        folds = company_folds(company, k=4)

        def error(l2: float) -> float:
            total = 0.0
            for f in range(4):
                test = folds == f
                self._fit(X[~test], y[~test], l2)
                total += np.abs(self._log_pay(X[test]) - y[test]).sum()
            return total

        return min(self.CHOICES, key=error)

    def _log_pay(self, X: np.ndarray) -> np.ndarray:
        return (X - self.mean) / self.std @ self.w + self.b

    def predict(self, rows: Salaries) -> np.ndarray:
        return np.exp(self._log_pay(feature_matrix(rows)))

    def effects(self) -> dict[str, float]:
        """What each feature multiplies pay by, compared with a mid-level US job."""
        return dict(zip(NAMES, np.exp(self.w / self.std).tolist(), strict=True))
