"""Cross-validation: every row is in the test set exactly once.

Two ways to cut the data into folds, and the difference matters:

random_folds   any job can land anywhere. A company's near-identical jobs end up
               on both sides, so a model can score well by recognising the
               company instead of learning what makes a job pay more.
company_folds  a company's jobs all stay in one fold. The test asks the question
               Limen has to answer: how well do we do on a company we have
               never seen?
"""

from __future__ import annotations

import numpy as np


def random_folds(n: int, k: int = 5, seed: int = 0) -> np.ndarray:
    """Fold number (0..k-1) for each of n rows."""
    return np.random.default_rng(seed).permutation(n) % k


def company_folds(company: np.ndarray, k: int = 5) -> np.ndarray:
    """Fold number per row, never splitting a company. Biggest company first, each
    into the emptiest fold so far, which keeps fold sizes close."""
    names, counts = np.unique(company, return_counts=True)
    if len(names) < k:
        raise ValueError(f"{len(names)} companies cannot fill {k} folds")
    fold_of: dict[str, int] = {}
    sizes = np.zeros(k, dtype=int)
    for i in np.argsort(-counts, kind="stable"):
        fold = int(np.argmin(sizes))
        fold_of[names[i]] = fold
        sizes[fold] += counts[i]
    return np.array([fold_of[c] for c in company])
