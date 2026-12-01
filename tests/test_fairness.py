"""Tests for the fairness helpers (E2-E4) on toy data."""

import math

import numpy as np
import pandas as pd
import pytest

from src.fairness import (
    apply_site_thresholds,
    disaggregate,
    group_metrics,
    haversine_km,
    parse_position,
    sensor_summary,
    site_thresholds,
    wilson_interval,
)


def test_wilson_interval_handles_zero_successes_and_no_trials():
    low, high = wilson_interval(0, 9)
    assert low == 0 and 0.25 < high < 0.35
    assert all(math.isnan(v) for v in wilson_interval(0, 0))


def test_group_metrics_counts_what_a_user_sees():
    m = group_metrics(pd.Series([1, 1, 0, 0, 1]), pd.Series([1, 0, 1, 0, 0]))
    assert (m["positives"], m["caught"], m["missed"], m["false_alarms"]) == (3, 1, 2, 1)
    assert m["recall"] == pytest.approx(1 / 3) and m["precision"] == pytest.approx(0.5)


def _preds():
    dates = pd.to_datetime(["2026-01-05", "2026-01-06", "2026-06-01", "2026-06-02"] * 2)
    return pd.DataFrame({
        "site": ["a"] * 4 + ["b"] * 4,
        "date": dates,
        "label": [1, 1, 0, 1, 1, 1, 0, 0],
        "model_warn": [1, 1, 0, 1, 0, 0, 0, 0],
        "naive_warn": [1, 0, 0, 0, 1, 0, 0, 0],
    })


def test_disaggregate_covers_every_site_period_and_method_and_flags_the_bad_site():
    table = disaggregate(_preds())
    assert set(table["method"]) == {"final model", "naive rule"}
    assert {"all", "a", "b"} == set(table["site"])
    assert {"all", "Harmattan", "other months"} == set(table["period"])
    model = table.loc[table["method"] == "final model"].set_index(["site", "period"])
    assert model.loc[("all", "all"), "recall"] == pytest.approx(3 / 5)
    assert model.loc[("b", "all"), "recall"] == 0
    assert bool(model.loc[("b", "all"), "much_worse_recall"])
    assert not bool(model.loc[("a", "all"), "much_worse_recall"])
    assert model["few_positives"].all()  # toy data: every group has < 10 unhealthy days


def _cv(n=200, seed=0):
    rng = np.random.default_rng(seed)
    site = np.repeat(["high", "low", "tiny"], [n, n, 20])
    label = rng.random(len(site)) < 0.3
    # The "low" site gets systematically lower probabilities for the same outcome.
    shift = np.select([site == "high", site == "low"], [0.3, -0.2], 0.0)
    prob = np.clip(0.4 + 0.3 * label + shift + rng.normal(0, 0.1, len(site)), 0, 1)
    label[site == "tiny"] = False
    label[np.flatnonzero(site == "tiny")[:2]] = True
    return pd.DataFrame({"site": site, "label": label.astype(int), "prob": prob})


def test_site_thresholds_lower_the_bar_where_probabilities_run_low():
    cv = _cv()
    table = site_thresholds(cv, recall_target=0.8, min_positives=10).set_index("site")
    assert table.loc["low", "threshold"] < table.loc["high", "threshold"]
    assert table.loc["tiny", "source"].startswith("shared")
    assert table.loc["tiny", "threshold"] == table.loc["tiny", "shared_threshold"]
    # Each site with its own threshold reaches the recall target on its folds.
    for site in ("high", "low"):
        g = cv.loc[cv["site"] == site]
        warn = apply_site_thresholds(g, table.reset_index(), default=0.5, prob_column="prob")
        assert group_metrics(g["label"], warn)["recall"] >= 0.8


def test_apply_site_thresholds_uses_default_for_unknown_sites():
    preds = pd.DataFrame({"site": ["a", "z"], "model_prob": [0.3, 0.3]})
    thresholds = pd.DataFrame({"site": ["a"], "threshold": [0.2]})
    assert apply_site_thresholds(preds, thresholds, default=0.5).tolist() == [1, 0]


def test_positions_and_distance():
    assert parse_position("5.651_-0.186") == (5.651, -0.186)
    # One degree of latitude is about 111 km.
    assert haversine_km(0, 0, 1, 0) == pytest.approx(111.2, abs=0.2)


def test_sensor_summary_keeps_only_sensors_with_pm25_and_adds_positions():
    completeness = pd.DataFrame({
        "month": ["2024-01", "2024-02", "2024-01"],
        "sensor_id": [1, 1, 2],
        "p2_rows": [10, 10, 0],
        "days_with_p2": [31, 14, 0],
        "expected_days": [31, 29, 31],
    })
    out = sensor_summary(completeness)
    assert out["sensor_id"].tolist() == [1]
    assert out.loc[0, "day_coverage"] == pytest.approx(45 / 60)
    sites = pd.DataFrame({"site": ["1"], "lat": [5.6], "lon": [-0.2],
                          "colocation_group": ["5.600_-0.200"]})
    assert sensor_summary(completeness, sites).loc[0, "lat"] == 5.6


def test_mitigation_script_runs_end_to_end_on_toy_splits():
    """The --mitigation path: thresholds from validation folds only, then the test rows."""
    import importlib.util

    from src import config
    from tests.test_final import _rows

    spec = importlib.util.spec_from_file_location(
        "make_fairness", config.ROOT / "scripts" / "make_fairness.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    a, b = _rows(400, "2023-09-01", 1), _rows(400, "2023-09-01", 2)
    b["site"] = "b"
    tuning = pd.concat([a, b], ignore_index=True)
    splits = {"train": tuning.loc[tuning["date"] < "2024-06-01"],
              "validation": tuning.loc[tuning["date"] >= "2024-06-01"]}
    preds = pd.DataFrame({"site": ["a", "b"], "date": pd.to_datetime(["2025-01-01"] * 2),
                          "label": [1, 0], "model_prob": [0.9, 0.1],
                          "model_warn": [1, 0], "naive_warn": [1, 0]})
    thresholds, table = module.mitigation(preds, splits)
    assert set(thresholds["site"]) == {"a", "b"}
    assert {"rolling folds Mar 2024 to Mar 2025", "test 2025/26"} == set(table["split"])
    assert "final model + site thresholds" in set(table["method"])


def test_unscored_bad_days_count_as_missed():
    from src.fairness import add_unscored_bad_days

    table = pd.DataFrame({
        "split": ["test 2025/26", "test 2025/26", "test 2025/26"],
        "site": ["all", "A", "A"], "period": ["all", "all", "Harmattan"],
        "positives": [48, 9, 6], "caught": [29, 0, 0],
    })
    summary = pd.DataFrame({"split": ["train", "test", "test"], "site": ["A", "all", "A"],
                            "positives": [99, 52, 12]})
    out = add_unscored_bad_days(table, summary)
    assert out["unscored_positives"].tolist()[:2] == [4, 3]
    assert round(out["recall_all_bad_days"].iloc[0], 4) == round(29 / 52, 4)
    assert pd.isna(out["labelled_positives"].iloc[2])  # no labelled count per season period
