"""LightGBM, the professional version of ml/scratch/boosting.py, as a yardstick.

Same features, same splits. If it is far ahead of ours, our code is leaving something
on the table; if it isn't, the limit is the data.
"""

from __future__ import annotations

import numpy as np

from ml.training.data import Salaries
from ml.training.features import feature_matrix
from ml.training.tuning import choose


class LightGBM:
    CHOICES = tuple((leaves, trees) for leaves in (4, 8) for trees in (50, 100, 200))

    @staticmethod
    def _train(setting: tuple[int, int], X: np.ndarray, y: np.ndarray):
        import lightgbm  # only needed for the benchmark, not by the nightly job

        leaves, trees = setting
        params = {
            "objective": "regression", "num_leaves": leaves, "learning_rate": 0.1,
            "min_data_in_leaf": 15, "verbose": -1, "seed": 0, "num_threads": 2,
        }  # fmt: skip
        return lightgbm.train(params, lightgbm.Dataset(X, y), num_boost_round=trees)

    def fit(self, train: Salaries) -> LightGBM:
        X, y = feature_matrix(train), np.log(train.pay)
        self.chosen = choose(
            self.CHOICES,
            lambda setting, X_tr, y_tr, X_te: self._train(setting, X_tr, y_tr).predict(X_te),
            X,
            y,
            train.company,
        )
        self.model = self._train(self.chosen, X, y)
        return self

    def predict(self, rows: Salaries) -> np.ndarray:
        return np.exp(self.model.predict(feature_matrix(rows)))
