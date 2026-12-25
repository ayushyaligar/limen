"""Score the salary models. Run from the repo root:

    python -m ml.training.evaluate

Error = |predicted - actual|, in annual PPP dollars.
    MAE        the average error; the number to beat
    MAE %      the same as a share of the actual salary
    within 20% how often a prediction is close enough to be useful
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import psycopg

from ml.scratch.baselines import CompanyMedian, CountryMedian
from ml.training.data import Salaries, load_salaries
from ml.training.split import company_folds, random_folds
from pipelines.common.db import database_url


def cross_predict(make_model: Callable, data: Salaries, folds: np.ndarray) -> np.ndarray:
    """A prediction for every row, each from a model that never saw that row's fold."""
    predicted = np.empty(len(data))
    for fold in np.unique(folds):
        test = folds == fold
        predicted[test] = make_model().fit(data.take(~test)).predict(data.take(test))
    return predicted


def scores(actual: np.ndarray, predicted: np.ndarray) -> tuple[float, float, float]:
    error = np.abs(predicted - actual)
    share = error / actual
    return float(error.mean()), float(share.mean()), float((share <= 0.20).mean())


def main() -> None:
    with psycopg.connect(database_url()) as conn:
        data = load_salaries(conn)
    companies = len(np.unique(data.company))
    print(f"{len(data)} salaries at {companies} companies")
    for c in np.unique(data.country):
        mine = data.country == c
        q25, q50, q75 = np.percentile(data.pay[mine], [25, 50, 75])
        print(
            f"  {c}: {mine.sum():>5} jobs, {len(np.unique(data.company[mine])):>2} companies,"
            f" median {q50:,.0f} (middle half {q25:,.0f} - {q75:,.0f})"
        )

    splits = {
        "random split (leaky)": random_folds(len(data)),
        "split by company (honest)": company_folds(data.company),
    }
    models = {"country median": CountryMedian, "company median (cheat)": CompanyMedian}
    for split_name, folds in splits.items():
        print(f"\n== {split_name}")
        print(f"  {'':<24}{'':<4}{'MAE':>9}{'MAE %':>8}{'within 20%':>12}")
        for model_name, make in models.items():
            predicted = cross_predict(make, data, folds)
            for c in np.unique(data.country):
                mine = data.country == c
                mae, share, near = scores(data.pay[mine], predicted[mine])
                print(f"  {model_name:<24}{c:<4}{mae:>9,.0f}{share:>8.1%}{near:>12.0%}")

    folds = splits["split by company (honest)"]
    predicted = cross_predict(CountryMedian, data, folds)
    print("\nCountry median, MAE in each company fold (how much luck is in one split):")
    print(
        "  "
        + "  ".join(
            f"{scores(data.pay[folds == f], predicted[folds == f])[0]:,.0f}"
            for f in np.unique(folds)
        )
    )


if __name__ == "__main__":
    main()
