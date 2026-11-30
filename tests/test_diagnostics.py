"""Smoke tests: every diagnostic chart renders and saves from toy predictions."""

import matplotlib

matplotlib.use("Agg")

import numpy as np
import pandas as pd

from src import diagnostics as dx
from src.final import fit_final
from src.tuning import Candidate
from tests.test_evaluate_models import _toy


def _preds(n=200, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-10-01", periods=n, freq="D")
    label = (rng.random(n) < 0.2).astype(int)
    prob = np.clip(label * 0.5 + rng.random(n) * 0.5, 0, 1)
    today = 20 + 30 * label + rng.normal(0, 5, n)
    return pd.DataFrame({
        "site": "a", "date": dates, "label": label, "pm25_today": today,
        "model_prob": prob, "model_warn": (prob >= 0.5).astype(int),
        "naive_score": today, "naive_warn": (today > 35).astype(int),
        "climatology": 0.2, "harmattan": dates.month.isin([11, 12, 1, 2]),
    })


def test_all_charts_render_and_save(tmp_path):
    preds = _preds()
    dx.pr_curve(preds, 0.5, tmp_path / "pr.png")
    dx.confusion_matrices(preds, tmp_path / "cm.png")
    dx.calibration(preds, preds.rename(columns={"model_prob": "prob"}), tmp_path / "cal.png")
    dx.errors_by_month(preds, tmp_path / "err.png")
    daily = pd.DataFrame({"site": "a", "date": preds["date"] + pd.Timedelta(days=1),
                          "pm25_mean": preds["pm25_today"]})
    dx.timeline(preds, daily, "a", 0.5, "2025-11-01", "2026-02-01", tmp_path / "tl.png")
    rows = _toy(200, "2024-01-01", 1)
    cand = Candidate("Logistic regression", {"C": 0.3, "class_weight": None}, "PM2.5 history")
    model = fit_final(cand, rows)
    imp = dx.permutation_importances(model, rows, cand.features, n_repeats=3)
    assert len(imp) == len(cand.features)
    dx.importance_chart(imp, tmp_path / "imp.png")
    assert len(list(tmp_path.glob("*.png"))) == 6
