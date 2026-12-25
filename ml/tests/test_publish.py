import numpy as np

from ml.training.data import Salaries
from ml.training.features import fields, level
from ml.training.publish import LEVELS, ROLES, predictions


def test_every_example_title_switches_on_what_it_claims():
    for title, field in ROLES.values():
        for lvl, pattern in LEVELS.items():
            job = pattern.format(title)
            assert level(job) == lvl, job
            assert fields(job) == ({field} if field else set()), job


def test_predictions():
    rng = np.random.default_rng(0)
    titles = np.array(["Software Engineer", "Senior Software Engineer"] * 100)
    pay = np.where(titles == titles[1], 150_000, 100_000) * np.exp(rng.normal(0, 0.1, 200))
    company = np.array([f"c{i % 14}" for i in range(200)])
    rows = predictions(Salaries(company, np.array(["US"] * 200), titles, pay))
    # Only software jobs, mid and senior, were in the data: no guesses about the rest.
    assert {(r["role"], r["level"]) for r in rows} == {("software", "mid"), ("software", "senior")}
    senior = next(r for r in rows if r["role"] == "software" and r["level"] == "senior")
    assert senior["p25"] < senior["p50"] < senior["p75"]
    assert 140_000 < senior["p50"] < 160_000
    assert (senior["similar"], senior["jobs"], senior["companies"]) == (100, 200, 14)
