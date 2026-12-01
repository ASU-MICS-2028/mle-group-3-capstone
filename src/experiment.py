"""Shared steps for the modelling notebooks: load data, fit, score, compare.

Protocol: models are fitted on the training season (2023/24) and compared on the
validation season (2024/25). The test season (2025/26) is not touched here; it is
scored once, with the final model and threshold, in M6.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from src import config
from sklearn.metrics import average_precision_score

from src.evaluate import block_bootstrap_ci, evaluate, precision_at_recall
from src.features import make_features
from src.labels import drop_sparse_sites, make_next_day_label
from src.models import ModelSpec, climatology_probability, naive_rule_score
from src.validation import rolling_folds, season_split

DEFAULT_THRESHOLD = 0.5
"""Probability cut-off used for the comparison tables only. With balanced class
weights this leans towards recall; the deployed threshold is chosen in M6."""


def load_modelling_table(
    daily_path: Path = config.DAILY_PM25_FILE, exogenous_path: Path = config.EXOGENOUS_FILE
) -> pd.DataFrame:
    """Labelled site-days joined with their features (sparse sites removed)."""
    daily = pd.read_csv(daily_path)
    exogenous = pd.read_csv(exogenous_path) if Path(exogenous_path).exists() else None
    labelled = drop_sparse_sites(make_next_day_label(daily))
    labelled = labelled[["site", "date", "target_date", "pm25_target", "label"]]
    table = labelled.merge(make_features(daily, exogenous), on=["site", "date"], how="left")
    return table.loc[table["label"].notna()].reset_index(drop=True)


def load_splits() -> dict[str, pd.DataFrame]:
    return season_split(load_modelling_table())


def scorable(rows: pd.DataFrame) -> pd.DataFrame:
    """Rows every method can score: today's PM2.5 so far must be known."""
    return rows.loc[rows["pm25_today"].notna()].reset_index(drop=True)


def fit(spec: ModelSpec, train: pd.DataFrame):
    model = spec.build()
    X = train[spec.features]
    if spec.family == "regression":
        rows = train["pm25_target"].notna()
        return model.fit(X.loc[rows], train.loc[rows, "pm25_target"])
    return model.fit(X, train["label"].astype(int))


def predict_proba(model, spec: ModelSpec, rows: pd.DataFrame) -> np.ndarray:
    return model.predict_proba(rows[spec.features])[:, 1]


def compare(
    specs: list[ModelSpec],
    train: pd.DataFrame,
    rows: pd.DataFrame,
    threshold: float = DEFAULT_THRESHOLD,
    include_references: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Fit each spec on ``train`` and score it on ``rows``.

    Returns (results table, per-row predictions). The naive rule and climatology are
    added as references. Every method is scored on the same rows.
    """
    rows = scorable(rows)
    persistence = (naive_rule_score(rows) > config.PM25_THRESHOLD).astype(float).to_numpy()
    climatology = climatology_probability(train, rows).to_numpy()
    predictions = rows[["site", "date", "label", "pm25_today"]].copy()
    results = []

    y = rows["label"].to_numpy().astype(int)
    naive_warn = persistence.astype(bool)
    naive_recall = float(naive_warn[y == 1].mean()) if (y == 1).any() else np.nan

    def record(name, family, score, warn, prob):
        predictions[name] = score
        metrics = evaluate(rows, score, warn, prob, persistence, climatology)
        if name.startswith("Naive rule"):
            matched = {"matched_recall": metrics["recall"], "matched_precision": metrics["precision"],
                       "matched_warning_rate": metrics["warning_rate"]}
        else:
            matched = precision_at_recall(y, score, naive_recall)
        results.append({"model": name, "family": family, **metrics, **matched})

    if include_references:
        record("Naive rule (tomorrow = today)", "reference",
               naive_rule_score(rows).to_numpy(), persistence.astype(int), persistence)
        record("Climatology (monthly rate)", "reference",
               climatology, (climatology >= threshold).astype(int), climatology)
    for spec in specs:
        model = fit(spec, train)
        prob = predict_proba(model, spec, rows)
        calibrated = prob if spec.family != "regression" else None
        record(spec.name, spec.family, prob, (prob >= threshold).astype(int), calibrated)
    return pd.DataFrame(results), predictions


RESULT_COLUMNS = [
    "model", "family", "rows", "positives", "recall", "precision", "f1", "warning_rate",
    "pr_auc", "roc_auc", "brier", "bss_vs_persistence", "bss_vs_climatology",
    "onset_days", "onset_recall", "clearing_days", "clearing_specificity",
    "matched_recall", "matched_precision", "matched_warning_rate",
]


def tidy(results: pd.DataFrame) -> pd.DataFrame:
    return results[RESULT_COLUMNS].round(3)


NAIVE = "Naive rule (tomorrow = today)"


def paired_ci_vs_naive(predictions: pd.DataFrame, models: list[str], n_boot: int = 1000) -> pd.DataFrame:
    """Difference from the naive rule in PR-AUC and in precision at the naive rule's
    recall, with 95% week-block bootstrap intervals (same resampled weeks for both)."""
    y_all = predictions["label"].astype(int)
    naive_recall = float((predictions[NAIVE] > config.PM25_THRESHOLD)[y_all == 1].mean())

    def naive_precision(s):
        warn = s[NAIVE] > config.PM25_THRESHOLD
        return ((warn) & (s["label"] == 1)).sum() / max(int(warn.sum()), 1)

    records = []
    for model in models:
        def d_prauc(s, m=model):
            y = s["label"].astype(int)
            return average_precision_score(y, s[m]) - average_precision_score(y, s[NAIVE])

        def d_precision(s, m=model):
            return precision_at_recall(s["label"], s[m], naive_recall)["matched_precision"] - naive_precision(s)

        for name, fn in [("pr_auc_minus_naive", d_prauc), ("matched_precision_minus_naive", d_precision)]:
            est, low, high = block_bootstrap_ci(predictions, fn, n_boot=n_boot)
            records.append({"model": model, "metric": name, "estimate": est,
                            "ci_low": low, "ci_high": high})
    return pd.DataFrame(records).round(3)


def evaluation_windows(splits: dict[str, pd.DataFrame]) -> list[tuple[str, pd.DataFrame, pd.DataFrame]]:
    """(name, train, evaluate) for the validation season and each usable rolling fold.
    None of them reaches the test season."""
    windows = [("validation 2024/25", splits["train"], splits["validation"])]
    tuning = pd.concat([splits["train"], splits["validation"]], ignore_index=True)
    first = pd.Timestamp(config.VALIDATION_START) - pd.DateOffset(months=6)
    for fold in rolling_folds(tuning, first, config.TEST_START, block_months=3):
        windows.append((f"fold {fold.test_start:%Y-%m} to {fold.test_end:%Y-%m}",
                        tuning.loc[fold.train_index], tuning.loc[fold.test_index]))
    return windows


def compare_feature_sets(
    splits: dict[str, pd.DataFrame], feature_sets: dict[str, list[str]], builders: dict
) -> pd.DataFrame:
    """Score each (model, feature set) on every evaluation window; long format."""
    from src.models import ModelSpec

    specs = [ModelSpec(f"{m} | {fs}", "classifier", cols, build)
             for fs, cols in feature_sets.items() for m, build in builders.items()]
    frames = []
    for name, train, rows in evaluation_windows(splits):
        results, _ = compare(specs, train, rows)
        frames.append(results.assign(window=name))
    return pd.concat(frames, ignore_index=True)
