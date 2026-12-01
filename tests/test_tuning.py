"""Tests for rolling-origin tuning (M5), including two scoring bugs found during M5."""

import numpy as np
import pandas as pd

from src.tuning import (
    Candidate,
    candidates,
    monthly_folds,
    out_of_sample,
    paired_difference,
    reference_predictions,
    select_final,
    summarise,
)
from tests.test_evaluate_models import _toy


def _tuning_rows():
    rows = pd.concat([_toy(400, "2023-09-01", 1)], ignore_index=True)
    rows["target_date"] = rows["date"] + pd.Timedelta(days=1)
    return rows


def test_naive_rule_is_ranked_by_todays_pm25_not_its_yes_no_warning():
    rows = _tuning_rows()
    folds = monthly_folds(rows, first="2024-03-01", end="2024-10-01")
    naive = reference_predictions(rows, folds)
    pooled = summarise(naive)
    y = naive["label"].astype(int)
    from sklearn.metrics import average_precision_score
    assert pooled["pr_auc"] == average_precision_score(y, naive["pm25_today"])
    assert pooled["pr_auc"] != average_precision_score(y, naive["prob"])


def test_paired_difference_uses_each_sides_ranking_score():
    rows = _tuning_rows()
    folds = monthly_folds(rows, first="2024-03-01", end="2024-10-01")
    naive = reference_predictions(rows, folds)
    same = naive.drop(columns="score").assign(prob=naive["score"] / naive["score"].max())
    diff = paired_difference(same, naive, n_boot=50).set_index("metric")
    # A model that ranks exactly like today's PM2.5 must tie the naive rule on PR-AUC.
    assert abs(diff.loc["pr_auc_difference", "estimate"]) < 1e-9


def test_folds_never_train_on_the_month_they_predict():
    rows = _tuning_rows()
    for fold in monthly_folds(rows, first="2024-03-01", end="2024-10-01"):
        train, test = rows.loc[fold.train_index], rows.loc[fold.test_index]
        assert train["target_date"].max() < test["date"].min()


def test_grid_and_selection_prefers_better_probabilities_among_ranking_ties():
    assert len(candidates()) == 80
    table = pd.DataFrame({
        "model": ["ref", "a", "b", "c"],
        "family": ["reference", "Gradient boosting", "Logistic regression", "Random forest"],
        "pr_auc": [0.88, 0.895, 0.892, 0.85],
        "bss_vs_persistence": [0.0, 0.07, 0.26, 0.30],
    })
    assert select_final(table, pr_auc_tolerance=0.005)["model"] == "b"  # c is not tied on PR-AUC


def test_out_of_sample_predictions_cover_each_test_row_once():
    rows = _tuning_rows()
    folds = monthly_folds(rows, first="2024-03-01", end="2024-10-01")
    cand = Candidate("Logistic regression", {"C": 0.1, "class_weight": None}, "PM2.5 history")
    preds = out_of_sample(cand, rows, folds)
    assert not preds.duplicated(["site", "date"]).any()
    assert preds["prob"].between(0, 1).all() and (preds["score"] == preds["prob"]).all()
