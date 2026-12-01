"""Tests for metrics (src/evaluate.py) and the model line-up (src/models.py)."""

import numpy as np
import pandas as pd
import pytest

from src.evaluate import (
    block_bootstrap_ci,
    brier_skill,
    change_day_metrics,
    precision_at_recall,
    threshold_for_recall,
)
from src.experiment import compare
from src.models import MODEL_FEATURES, climatology_probability, model_specs


def test_threshold_for_recall_reaches_the_target_with_the_highest_cutoff():
    y = np.array([1, 1, 1, 1, 0, 0])
    score = np.array([0.9, 0.8, 0.4, 0.2, 0.5, 0.1])
    assert threshold_for_recall(y, score, 0.5) == 0.8
    assert threshold_for_recall(y, score, 0.75) == 0.4
    out = precision_at_recall(y, score, 0.75)
    assert out["matched_recall"] == 0.75
    assert out["matched_precision"] == pytest.approx(3 / 4)


def test_change_days_are_onsets_and_clearings_relative_to_today():
    y = np.array([1, 1, 0, 0])
    today = np.array([20.0, 50.0, 50.0, 20.0])  # onset, stays bad, clearing, stays clean
    warn = np.array([1, 1, 0, 0])
    out = change_day_metrics(y, warn, today, threshold=35)
    assert out["onset_days"] == 1 and out["onset_recall"] == 1.0
    assert out["clearing_days"] == 1 and out["clearing_specificity"] == 1.0


def test_brier_skill_is_zero_for_the_reference_and_positive_when_better():
    y = np.array([1, 0, 1, 0])
    ref = np.array([0.5, 0.5, 0.5, 0.5])
    assert brier_skill(y, ref, ref) == 0
    assert brier_skill(y, np.array([0.9, 0.1, 0.8, 0.2]), ref) > 0


def test_block_bootstrap_interval_contains_the_estimate():
    dates = pd.date_range("2024-01-01", periods=140, freq="D")
    rng = np.random.default_rng(0)
    rows = pd.DataFrame({"date": dates, "x": rng.normal(10, 1, len(dates))})
    est, low, high = block_bootstrap_ci(rows, lambda s: s["x"].mean(), n_boot=200)
    assert low <= est <= high
    assert high - low < 1.5


def test_climatology_uses_training_months_and_falls_back_to_overall():
    train = pd.DataFrame({"date": pd.to_datetime(["2024-01-05", "2024-01-06", "2024-07-01"]),
                          "label": [1, 0, 0]})
    rows = pd.DataFrame({"date": pd.to_datetime(["2025-01-10", "2025-03-10"])})
    assert climatology_probability(train, rows).tolist() == [0.5, pytest.approx(1 / 3)]


def _toy(n, start, seed):
    rng = np.random.default_rng(seed)
    dates = pd.date_range(start, periods=n, freq="D")
    level = 25 + 20 * np.sin(np.arange(n) / 15) + rng.normal(0, 4, n)
    frame = pd.DataFrame({"site": "a", "date": dates})
    for column in MODEL_FEATURES:
        frame[column] = rng.normal(0, 1, n)
    frame["pm25_today"] = level
    frame["pm25_yesterday"] = np.roll(level, 1)
    frame.loc[frame.index[:3], "cams_dust"] = np.nan  # imputer must cope
    frame["pm25_target"] = np.roll(level, -1) + rng.normal(0, 3, n)
    frame["label"] = (frame["pm25_target"] > 35).astype(int)
    return frame


def test_every_model_fits_and_scores_the_same_rows():
    train, rows = _toy(200, "2024-01-01", 1), _toy(80, "2024-08-01", 2)
    results, predictions = compare(model_specs(), train, rows)
    assert len(results) == 2 + len(model_specs())  # naive + climatology + models
    assert results["rows"].nunique() == 1
    assert results["pr_auc"].between(0, 1).all()
    for name in results["model"]:
        assert predictions[name].notna().all()
    naive = results.set_index("model").loc["Naive rule (tomorrow = today)"]
    assert naive["bss_vs_persistence"] == 0
    assert naive["matched_precision"] == naive["precision"]
