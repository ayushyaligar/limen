"""Predictors with no learning in them. A real model has to beat these.

Every model in ml/ has the same two methods: fit(training rows) and
predict(rows) -> annual PPP dollars.
"""

from __future__ import annotations

import numpy as np

from ml.training.data import Salaries


class CountryMedian:
    """The Phase 2 gate: predict the country's median salary for every job.

    Why the median: it is the single number with the smallest average absolute
    error, so it's the strongest constant guess when we score with that error.
    """

    def fit(self, train: Salaries) -> CountryMedian:
        self.overall = float(np.median(train.pay))
        self.by_country = {
            c: float(np.median(train.pay[train.country == c])) for c in np.unique(train.country)
        }
        return self

    def predict(self, rows: Salaries) -> np.ndarray:
        return np.array([self.by_country.get(c, self.overall) for c in rows.country])


class CompanyMedian:
    """A cheat, kept to expose leaky splits: predict the company's own median in that
    country. Looks great on a random split; on an unseen company it knows nothing and
    falls back to the country median."""

    def fit(self, train: Salaries) -> CompanyMedian:
        self.fallback = CountryMedian().fit(train)
        self.known = {
            (co, c): float(np.median(train.pay[(train.company == co) & (train.country == c)]))
            for co, c in set(zip(train.company, train.country, strict=True))
        }
        return self

    def predict(self, rows: Salaries) -> np.ndarray:
        guess = self.fallback.predict(rows)
        for i, key in enumerate(zip(rows.company, rows.country, strict=True)):
            guess[i] = self.known.get(key, guess[i])
        return guess
