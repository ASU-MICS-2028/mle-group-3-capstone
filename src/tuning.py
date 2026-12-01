"""Rolling-origin validation and light tuning (M5).

Each calendar month from March 2024 to the end of the validation season is
predicted by a model trained only on earlier data (purged so no training label
falls inside the month). That mirrors a deployed model retrained monthly. The
out-of-sample predictions from every month are pooled and scored together, so
clean months (where only false alarms can happen) count as much as bad ones.
Per-month PR-AUC is also reported, as mean ± standard deviation, for months with
enough unhealthy days.

The test season (from ``config.TEST_START``) is never touched here.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product

import numpy as np
import pandas as pd

from src import config
from src.evaluate import (
    brier_skill,
    change_day_metrics,
    precision_at_recall,
    ranking_metrics,
    threshold_for_recall,
)
from src.models import (
    FEATURE_SETS,
    climatology_probability,
    decision_tree,
    gradient_boosting,
    logistic_regression,
    naive_rule_score,
    random_forest,
    svm,
)
from src.validation import rolling_folds

FIRST_CV_MONTH = "2024-03-01"


@dataclass(frozen=True)
class Candidate:
    """One model family + settings + feature set."""

    family: str
    params: dict = field(hash=False)
    feature_set: str = "PM2.5 history"

    @property
    def name(self) -> str:
        settings = ", ".join(f"{k}={v}" for k, v in self.params.items())
        return f"{self.family} ({settings}) | {self.feature_set}"

    @property
    def features(self) -> list[str]:
        return FEATURE_SETS[self.feature_set]

    def build(self):
        return BUILDERS[self.family](**self.params)


BUILDERS = {
    "Logistic regression": logistic_regression,
    "Decision tree": decision_tree,
    "Random forest": random_forest,
    "Gradient boosting": gradient_boosting,
    "SVM (RBF)": svm,
}

GRIDS = {
    "Logistic regression": {"C": [0.03, 0.1, 0.3, 1.0, 3.0], "class_weight": ["balanced", None]},
    "Decision tree": {"max_depth": [3, 5], "min_samples_leaf": [10, 30],
                      "class_weight": ["balanced", None]},
    "Random forest": {"min_samples_leaf": [5, 20], "max_features": ["sqrt", 0.5],
                      "class_weight": ["balanced_subsample", None], "n_estimators": [300]},
    "Gradient boosting": {"max_depth": [2, 3], "max_iter": [100, 300],
                          "class_weight": ["balanced", None]},
    "SVM (RBF)": {"C": [0.3, 1.0, 3.0], "class_weight": ["balanced", None]},
}
"""Small grids: a few settings per model, as the brief asks (M5)."""

TUNING_FEATURE_SETS = ["PM2.5 history", "PM2.5 + all drivers"]


def candidates(
    grids: dict[str, dict] = GRIDS, feature_sets: list[str] = TUNING_FEATURE_SETS
) -> list[Candidate]:
    out = []
    for family, grid in grids.items():
        keys = list(grid)
        for values in product(*(grid[k] for k in keys)):
            for feature_set in feature_sets:
                out.append(Candidate(family, dict(zip(keys, values)), feature_set))
    return out


def monthly_folds(tuning: pd.DataFrame, first: str = FIRST_CV_MONTH, end: str = config.TEST_START):
    """Expanding-window, one-month folds with at least one test row."""
    return list(rolling_folds(tuning, first, end, block_months=1, min_test_positives=0,
                              min_train_rows=60))


def out_of_sample(candidate: Candidate, tuning: pd.DataFrame, folds) -> pd.DataFrame:
    """Pooled out-of-sample predictions over all folds (rows where today's PM2.5 is known)."""
    parts = []
    for fold in folds:
        train, test = tuning.loc[fold.train_index], tuning.loc[fold.test_index]
        test = test.loc[test["pm25_today"].notna()]
        if test.empty:
            continue
        model = candidate.build().fit(train[candidate.features], train["label"].astype(int))
        part = test[["site", "date", "label", "pm25_today"]].copy()
        part["prob"] = model.predict_proba(test[candidate.features])[:, 1]
        part["score"] = part["prob"]
        part["climatology"] = climatology_probability(train, test).to_numpy()
        part["fold"] = fold.test_start.strftime("%Y-%m")
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


def reference_predictions(tuning: pd.DataFrame, folds) -> pd.DataFrame:
    """The naive rule's out-of-sample rows, in the same shape as ``out_of_sample``."""
    parts = []
    for fold in folds:
        train, test = tuning.loc[fold.train_index], tuning.loc[fold.test_index]
        test = test.loc[test["pm25_today"].notna()]
        if test.empty:
            continue
        part = test[["site", "date", "label", "pm25_today"]].copy()
        # Rank by today's PM2.5 (as in M4); its yes/no warning is the probability.
        part["score"] = naive_rule_score(test).to_numpy()
        part["prob"] = (part["score"] > config.PM25_THRESHOLD).astype(float)
        part["climatology"] = climatology_probability(train, test).to_numpy()
        part["fold"] = fold.test_start.strftime("%Y-%m")
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


def summarise(preds: pd.DataFrame, min_fold_positives: int = config.MIN_FOLD_POSITIVES) -> dict:
    """Pooled metrics plus per-fold PR-AUC mean ± std.

    Ranking metrics use ``score`` when present (the naive rule ranks by today's
    PM2.5, not by its 0/1 warning, which would understate it); Brier scores use
    ``prob``.
    """
    y = preds["label"].astype(int).to_numpy()
    prob = preds["prob"].to_numpy()
    score_col = "score" if "score" in preds else "prob"
    score = preds[score_col].to_numpy()
    persistence = (preds["pm25_today"] > config.PM25_THRESHOLD).astype(float).to_numpy()
    naive_recall = float(persistence[y == 1].mean())
    matched = precision_at_recall(y, score, naive_recall)
    cut_warn = score >= threshold_for_recall(y, score, naive_recall)
    change = change_day_metrics(y, cut_warn, preds["pm25_today"].to_numpy())
    per_fold = [
        ranking_metrics(g["label"].astype(int), g[score_col])["pr_auc"]
        for _, g in preds.groupby("fold")
        if g["label"].sum() >= min_fold_positives
    ]
    out = {
        "rows": len(preds),
        "positives": int(y.sum()),
        **ranking_metrics(y, score),
        "brier": float(np.mean((prob - y) ** 2)),
        "bss_vs_persistence": brier_skill(y, prob, persistence),
        "bss_vs_climatology": brier_skill(y, prob, preds["climatology"].to_numpy()),
        **matched,
        "onset_recall_at_matched": change["onset_recall"],
        "clearing_specificity_at_matched": change["clearing_specificity"],
        "fold_pr_auc_mean": float(np.mean(per_fold)) if per_fold else np.nan,
        "fold_pr_auc_std": float(np.std(per_fold, ddof=1)) if len(per_fold) > 1 else np.nan,
        "folds_scored": len(per_fold),
    }
    return out


def run_cv(tuning: pd.DataFrame, cands: list[Candidate]) -> tuple[pd.DataFrame, dict]:
    """Score every candidate. Returns (results table, {name: pooled predictions})."""
    folds = monthly_folds(tuning)
    rows, stored = [], {}
    naive = reference_predictions(tuning, folds)
    stored["Naive rule (tomorrow = today)"] = naive
    rows.append({"model": "Naive rule (tomorrow = today)", "family": "reference",
                 "feature_set": "-", "params": "-", **summarise(naive)})
    for cand in cands:
        preds = out_of_sample(cand, tuning, folds)
        stored[cand.name] = preds
        rows.append({"model": cand.name, "family": cand.family, "feature_set": cand.feature_set,
                     "params": str(cand.params), **summarise(preds)})
    table = pd.DataFrame(rows).sort_values("pr_auc", ascending=False).reset_index(drop=True)
    return table, stored


def best_per_family(table: pd.DataFrame, require_skill: bool = True) -> pd.DataFrame:
    """Best candidate per model family by pooled PR-AUC; optionally only those whose
    probabilities beat persistence (Brier skill > 0)."""
    pool = table.loc[table["family"] != "reference"]
    if require_skill and (pool["bss_vs_persistence"] > 0).any():
        pool = pool.loc[pool["bss_vs_persistence"] > 0]
    return pool.sort_values("pr_auc", ascending=False).groupby("family", sort=False).head(1)


def select_final(table: pd.DataFrame, pr_auc_tolerance: float = 0.005) -> pd.Series:
    """Choose the model to carry into M6.

    Candidates within ``pr_auc_tolerance`` of the best pooled PR-AUC are treated as
    tied on ranking (the differences are far smaller than their uncertainty); among
    those, pick the best probabilities (highest Brier skill vs persistence), since the
    app shows the chance of unhealthy air. Ties go to the simpler family, in the
    order of ``SIMPLICITY``.
    """
    pool = table.loc[table["family"] != "reference"].copy()
    tied = pool.loc[pool["pr_auc"] >= pool["pr_auc"].max() - pr_auc_tolerance].copy()
    tied["simplicity"] = tied["family"].map(SIMPLICITY).fillna(len(SIMPLICITY))
    tied = tied.sort_values(["bss_vs_persistence", "simplicity"], ascending=[False, True])
    return tied.iloc[0]


SIMPLICITY = {"Logistic regression": 0, "Decision tree": 1, "SVM (RBF)": 2,
              "Random forest": 3, "Gradient boosting": 4}


def _with_score(preds: pd.DataFrame) -> pd.DataFrame:
    """Ensure a ``score`` column (ranking value); models rank by their probability."""
    return preds if "score" in preds else preds.assign(score=preds["prob"])


def paired_difference(a: pd.DataFrame, b: pd.DataFrame, n_boot: int = 1000) -> pd.DataFrame:
    """Pooled-CV difference (a − b) in PR-AUC and Brier skill vs persistence, with 95%
    week-block bootstrap intervals over the same rows."""
    from src.evaluate import block_bootstrap_ci

    keys = ["site", "date"]
    a, b = _with_score(a), _with_score(b)
    merged = a.merge(b, on=keys, suffixes=("_a", "_b"))
    merged = merged.rename(columns={"label_a": "label", "pm25_today_a": "pm25_today"})
    score_a, score_b = "score_a", "score_b"

    def d_pr(s):
        y = s["label"].astype(int)
        return ranking_metrics(y, s[score_a])["pr_auc"] - ranking_metrics(y, s[score_b])["pr_auc"]

    def d_bss(s):
        y = s["label"].astype(int).to_numpy()
        pers = (s["pm25_today"] > config.PM25_THRESHOLD).astype(float).to_numpy()
        return brier_skill(y, s["prob_a"].to_numpy(), pers) - brier_skill(y, s["prob_b"].to_numpy(), pers)

    rows = []
    for name, fn in [("pr_auc_difference", d_pr), ("bss_vs_persistence_difference", d_bss)]:
        est, low, high = block_bootstrap_ci(merged, fn, n_boot=n_boot)
        rows.append({"metric": name, "estimate": est, "ci_low": low, "ci_high": high,
                     "rows": len(merged)})
    return pd.DataFrame(rows).round(3)
