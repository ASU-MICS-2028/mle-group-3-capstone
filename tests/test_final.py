"""Tests for the final-model step (M6) on toy data; the real test season is not used."""

import json

import joblib
import numpy as np
import pandas as pd

from src.final import choose_threshold, fit_final, save_model, score_test, season_results
from src.tuning import Candidate
from tests.test_evaluate_models import _toy


def _rows(n, start, seed):
    rows = _toy(n, start, seed)
    rows["target_date"] = rows["date"] + pd.Timedelta(days=1)
    return rows


CAND = Candidate("Logistic regression", {"C": 0.3, "class_weight": None}, "PM2.5 history")


def test_threshold_reaches_the_recall_target_on_validation_folds():
    tuning = _rows(400, "2023-09-01", 1)
    info = choose_threshold(CAND, tuning, recall_target=0.8)
    assert 0 < info["threshold"] < 1
    assert info["cv_recall"] >= 0.8


def test_save_model_writes_the_predict_py_contract(tmp_path):
    tuning = _rows(300, "2023-09-01", 1)
    model = fit_final(CAND, tuning)
    meta = save_model(model, CAND, {"threshold": 0.42, "recall_target": 0.8}, tuning,
                      tmp_path / "m.joblib", tmp_path / "m.json")
    saved = json.loads((tmp_path / "m.json").read_text())
    assert {"name", "threshold", "features", "trained_on"} <= set(saved)
    assert saved == json.loads(json.dumps(meta, default=str))
    reloaded = joblib.load(tmp_path / "m.joblib")
    proba = reloaded.predict_proba(tuning[saved["features"]].head(3))
    assert proba.shape == (3, 2)


def test_test_scoring_compares_model_and_naive_on_the_same_rows():
    tuning, test = _rows(300, "2023-09-01", 1), _rows(90, "2024-07-01", 2)
    model = fit_final(CAND, tuning)
    preds = score_test(model, CAND, 0.5, tuning, test)
    table = season_results(preds)
    overall = table.loc[table["subset"] == "all"].set_index("method")
    assert overall.loc["final model", "rows"] == overall.loc["naive rule", "rows"] == len(test)
    assert overall.loc["naive rule", "bss_vs_persistence"] == 0
    assert set(table["subset"]) >= {"all", "site a"}
    assert np.isfinite(overall.loc["final model", "pr_auc"])
