"""Tests for the experiment features and models: right values, no future information."""

import numpy as np
import pandas as pd
import pytest

from src.experiments import LogNormalRegression, adopted, extra_features, neural_net


def _daily():
    dates = pd.date_range("2024-01-01", periods=20, freq="D")
    a = pd.DataFrame({"site": "a", "date": dates, "pm25_mean": 20.0, "pm25_to_cutoff": 18.0})
    b = pd.DataFrame({"site": "b", "date": dates, "pm25_mean": 50.0, "pm25_to_cutoff": 30.0})
    a.loc[a["date"] == "2024-01-05", "pm25_mean"] = 60.0  # one bad day at site a
    return pd.concat([a, b], ignore_index=True)


def _row(feats, site, day):
    return feats.loc[(feats["site"] == site) & (feats["date"] == day)].iloc[0]


def test_values():
    feats = extra_features(_daily())
    row = _row(feats, "a", "2024-01-08")
    assert row["pm25_other_sites_today"] == 30.0  # site b before the cut-off, not its 50
    assert row["days_since_bad"] == 3  # bad on the 5th; D-1 counts as 1
    assert row["pm25_max_3d"] == 20.0  # today so far 18, D-1 20, D-2 20
    first = _row(feats, "a", "2024-01-01")
    assert first["days_since_bad"] == 30 and np.isnan(first["pm25_mean_14d"])
    assert _row(feats, "a", "2024-01-06")["pm25_max_3d"] == 60.0


def test_future_and_late_readings_do_not_change_today():
    daily = _daily()
    day = pd.Timestamp("2024-01-10")
    before = extra_features(daily)
    changed = daily.copy()
    later = changed["date"] > day
    changed.loc[later, ["pm25_mean", "pm25_to_cutoff"]] = 999.0  # anything after D
    changed.loc[changed["date"] == day, "pm25_mean"] = 999.0  # D's evening and night
    after = extra_features(changed)
    for site in ("a", "b"):
        pd.testing.assert_series_equal(_row(before, site, day), _row(after, site, day))


def test_lognormal_probability_rises_with_level():
    rng = np.random.default_rng(0)
    x = rng.uniform(5, 80, 300)
    X = pd.DataFrame({"log_today": np.log1p(x)})  # tomorrow's log level is linear in this
    level = pd.Series(np.expm1(np.log1p(x) + rng.normal(0, 0.2, 300)))
    new = pd.DataFrame({"log_today": np.log1p([10.0, 35.0, 70.0])})
    p = LogNormalRegression().fit(X, level).predict_proba(new)[:, 1]
    assert np.all(np.diff(p) > 0) and p[0] < 0.05 and p[2] > 0.95
    assert p[1] == pytest.approx(0.5, abs=0.1)


def test_adoption_rule():
    def table(low, diffs):
        return pd.DataFrame({"ci_low": low, "difference": diffs})
    assert adopted(table([0.001, -0.02, -0.01], [0.01, 0.0, -0.005]))
    assert not adopted(table([-0.001, -0.02, -0.01], [0.01, 0.0, 0.0]))  # nothing clears zero
    assert not adopted(table([0.001, -0.05, -0.01], [0.01, -0.02, 0.0]))  # another is worse


def test_neural_net_learns_and_handles_gaps():
    rng = np.random.default_rng(0)
    x = rng.uniform(5, 80, 400)
    train = pd.DataFrame({"today": x, "label": (x + rng.normal(0, 5, 400) > 35).astype(int)})
    train.loc[::25, "today"] = np.nan  # gaps are filled from training rows only
    test = pd.DataFrame({"today": [10.0, 70.0, np.nan]})
    p = neural_net((8,), features=["today"], seeds=(0, 1))(train, test)
    assert p.shape == (3,) and np.all((p >= 0) & (p <= 1))
    assert p[0] < 0.2 < 0.8 < p[1]
