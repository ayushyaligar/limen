import numpy as np
import pytest

from ml.scratch.baselines import CompanyMedian, CountryMedian
from ml.training.data import Salaries
from ml.training.evaluate import cross_predict, scores
from ml.training.split import company_folds, random_folds


def salaries(*rows):
    company, country, pay = zip(*rows, strict=True)
    title = np.array(["Engineer"] * len(rows))
    return Salaries(np.array(company), np.array(country), title, np.array(pay, float))


def test_random_folds_are_even_and_repeatable():
    folds = random_folds(103, k=5)
    assert sorted(np.bincount(folds)) == [20, 20, 21, 21, 21]
    assert (folds == random_folds(103, k=5)).all()


def test_company_folds_never_split_a_company():
    company = np.array(["big"] * 50 + ["mid"] * 20 + ["a"] * 9 + ["b"] * 8 + ["c"] * 7)
    folds = company_folds(company, k=3)
    assert all(len(set(folds[company == c])) == 1 for c in set(company))
    assert set(folds) == {0, 1, 2}
    with pytest.raises(ValueError):
        company_folds(company, k=6)


def test_country_median():
    model = CountryMedian().fit(
        salaries(("x", "US", 100), ("x", "US", 200), ("y", "US", 900), ("y", "CA", 50))
    )
    assert model.predict(salaries(("z", "US", 0), ("z", "CA", 0))).tolist() == [200, 50]


def test_company_median_knows_nothing_about_an_unseen_company():
    data = salaries(*[("x", "US", 100)] * 3, *[("y", "US", 300)] * 3, *[("z", "US", 300)] * 3)
    model = CompanyMedian().fit(data)
    assert model.predict(salaries(("x", "US", 0), ("new", "US", 0))).tolist() == [100, 300]


def test_cross_predict_never_trains_on_the_test_fold():
    data = salaries(("x", "US", 100), ("x", "US", 100), ("y", "US", 500))
    predicted = cross_predict(CountryMedian, data, np.array([0, 0, 1]))
    assert predicted.tolist() == [500, 500, 100]


def test_scores():
    mae, share, near = scores(np.array([100.0, 200.0]), np.array([110.0, 100.0]))
    assert (mae, round(share, 3), near) == (55.0, 0.3, 0.5)
