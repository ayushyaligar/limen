"""Score the salary models. Run from the repo root:

    python -m ml.training.evaluate           # every model, on companies it never saw
    python -m ml.training.evaluate --leak    # why we don't split jobs at random

Error = |predicted - actual|, in annual PPP dollars.
    MAE        the average error; the number to beat
    MAE %      the same as a share of the actual salary
    within 20% how often a prediction is close enough to be useful
"""

from __future__ import annotations

import argparse
from collections.abc import Callable

import numpy as np
import psycopg

from ml.scratch.baselines import CompanyMedian, CountryMedian
from ml.scratch.linear import LinearRegression
from ml.scratch.tree import DecisionTree
from ml.training.data import Salaries, load_salaries
from ml.training.features import feature_matrix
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


def improvement_range(
    company: np.ndarray, before: np.ndarray, after: np.ndarray, draws: int = 5_000
) -> tuple[float, float]:
    """95% range for how much the MAE falls, given which companies we happen to track.

    Bootstrap: redraw the list of companies with replacement many times and look at
    how much the answer moves. Companies, not jobs, because one company's jobs rise
    and fall together. If the range includes 0, the win could be luck.
    """
    names, index = np.unique(company, return_inverse=True)
    gain = np.bincount(index, weights=before - after)
    jobs = np.bincount(index)
    picks = np.random.default_rng(0).integers(len(names), size=(draws, len(names)))
    low, high = np.percentile(gain[picks].sum(1) / jobs[picks].sum(1), [2.5, 97.5])
    return float(low), float(high)


def print_scores(data: Salaries, predictions: dict[str, np.ndarray]) -> None:
    print(f"  {'':<24}{'':<4}{'MAE':>9}{'MAE %':>8}{'within 20%':>12}")
    for c in np.unique(data.country):
        mine = data.country == c
        for name, predicted in predictions.items():
            mae, share, near = scores(data.pay[mine], predicted[mine])
            print(f"  {name:<24}{c:<4}{mae:>9,.0f}{share:>8.1%}{near:>12.0%}")


def compare(data: Salaries) -> None:
    folds = company_folds(data.company)
    models = {
        "country median": CountryMedian,
        "linear regression": LinearRegression,
        "decision tree": DecisionTree,
    }
    predictions = {name: cross_predict(make, data, folds) for name, make in models.items()}
    print("\n== On companies the model never saw")
    print_scores(data, predictions)

    print("\n== Is the difference real? (MAE saved, 95% range over companies)")
    errors = {name: np.abs(predicted - data.pay) for name, predicted in predictions.items()}
    for name, versus in (
        ("linear regression", "country median"),
        ("decision tree", "country median"),
        ("decision tree", "linear regression"),
    ):
        for c in np.unique(data.country):
            mine = data.country == c
            before, after = errors[versus][mine], errors[name][mine]
            low, high = improvement_range(data.company[mine], before, after)
            verdict = "better" if low > 0 else "worse" if high < 0 else "can't tell"
            print(
                f"  {name} vs {versus:<18}{c:<4}{(before - after).mean():>8,.0f}"
                f"   ({low:,.0f} to {high:,.0f})  {verdict}"
            )

    model = LinearRegression().fit(data)
    jobs = feature_matrix(data).sum(axis=0).astype(int)
    print(f"\n== What the regression learned (all data, l2 = {model.chosen_l2})")
    print("   pay compared with a mid-level US job, other things equal")
    for (name, times), n in zip(model.effects().items(), jobs, strict=True):
        print(f"  {name:<18}{times - 1:>+6.0%}   {n:>4} jobs")

    tree = DecisionTree().fit(data)
    print(f"\n== The tree's first questions (all data, depth and min group = {tree.chosen})")
    print(tree.describe())


def show_leak(data: Salaries) -> None:
    models = {"country median": CountryMedian, "company median (cheat)": CompanyMedian}
    for title, folds in (
        ("random split (leaky)", random_folds(len(data))),
        ("split by company (honest)", company_folds(data.company)),
    ):
        print(f"\n== {title}")
        print_scores(data, {n: cross_predict(make, data, folds) for n, make in models.items()})


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m ml.training.evaluate")
    parser.add_argument("--leak", action="store_true", help="show what a random split hides")
    args = parser.parse_args()
    with psycopg.connect(database_url()) as conn:
        data = load_salaries(conn)
    print(f"{len(data)} salaries at {len(np.unique(data.company))} companies")
    for c in np.unique(data.country):
        mine = data.country == c
        q25, q50, q75 = np.percentile(data.pay[mine], [25, 50, 75])
        print(
            f"  {c}: {mine.sum():>5} jobs, {len(np.unique(data.company[mine])):>2} companies,"
            f" median {q50:,.0f} (middle half {q25:,.0f} - {q75:,.0f})"
        )
    show_leak(data) if args.leak else compare(data)


if __name__ == "__main__":
    main()
