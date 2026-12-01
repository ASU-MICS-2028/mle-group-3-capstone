"""Metrics for next-day warnings, including skill over simple references.

Accuracy is never reported: with about 1 unhealthy day in 4, "always safe" is 75%
accurate and useless. We report:

* recall (share of unhealthy days warned about), precision (share of warnings that
  were right), F1, at a stated threshold;
* PR-AUC (average precision) and ROC-AUC, which do not depend on a threshold;
* Brier score and Brier skill score against persistence ("tomorrow = today") and
  climatology (the training season's unhealthy share for that month);
* change-day results: onset recall (today clean, tomorrow unhealthy) and clearing
  specificity (today unhealthy, tomorrow clean). These are the days where the naive
  rule is wrong by construction, so they show what a model adds.
* block-bootstrap confidence intervals, resampling whole weeks (both sites
  together) because neighbouring days are strongly correlated.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)

from src import config


def threshold_metrics(y: np.ndarray, warn: np.ndarray) -> dict[str, float]:
    y, warn = np.asarray(y).astype(int), np.asarray(warn).astype(int)
    return {
        "recall": recall_score(y, warn, zero_division=0),
        "precision": precision_score(y, warn, zero_division=0),
        "f1": f1_score(y, warn, zero_division=0),
        "warning_rate": float(warn.mean()),
    }


def ranking_metrics(y: np.ndarray, score: np.ndarray) -> dict[str, float]:
    y = np.asarray(y).astype(int)
    if y.min() == y.max():
        return {"pr_auc": np.nan, "roc_auc": np.nan}
    return {"pr_auc": average_precision_score(y, score), "roc_auc": roc_auc_score(y, score)}


def threshold_for_recall(y: np.ndarray, score: np.ndarray, target_recall: float) -> float:
    """Highest score cut-off whose recall is at least ``target_recall`` (warn when score >= it)."""
    y, score = np.asarray(y).astype(int), np.asarray(score, dtype=float)
    positives = np.sort(score[y == 1])[::-1]
    if len(positives) == 0:
        return np.nan
    needed = int(np.ceil(target_recall * len(positives)))
    return float(positives[max(needed, 1) - 1])


def precision_at_recall(y: np.ndarray, score: np.ndarray, target_recall: float) -> dict[str, float]:
    """Precision (and the warning rate) when the cut-off is set to reach ``target_recall``.

    Used to compare models with the naive rule at the SAME recall. The cut-off is set
    on the rows being scored, so treat it as a like-for-like comparison, not as a
    deployable threshold (that is chosen on validation data in M6).
    """
    cut = threshold_for_recall(y, score, target_recall)
    warn = np.asarray(score) >= cut
    return {
        "matched_recall": recall_score(np.asarray(y).astype(int), warn, zero_division=0),
        "matched_precision": precision_score(np.asarray(y).astype(int), warn, zero_division=0),
        "matched_warning_rate": float(warn.mean()),
    }


def brier_skill(y: np.ndarray, prob: np.ndarray, reference: np.ndarray) -> float:
    """1 - Brier(model) / Brier(reference). Above 0 means better than the reference."""
    ref = brier_score_loss(np.asarray(y).astype(int), np.clip(reference, 0, 1))
    if ref == 0:
        return np.nan
    return 1 - brier_score_loss(np.asarray(y).astype(int), np.clip(prob, 0, 1)) / ref


def change_day_metrics(
    y: np.ndarray, warn: np.ndarray, today: np.ndarray, threshold: float = config.PM25_THRESHOLD
) -> dict[str, float]:
    y, warn, today = np.asarray(y).astype(int), np.asarray(warn).astype(int), np.asarray(today)
    onset = (today <= threshold) & (y == 1)
    clearing = (today > threshold) & (y == 0)
    return {
        "onset_days": int(onset.sum()),
        "onset_recall": float(warn[onset].mean()) if onset.any() else np.nan,
        "clearing_days": int(clearing.sum()),
        "clearing_specificity": float((1 - warn[clearing]).mean()) if clearing.any() else np.nan,
    }


def evaluate(
    rows: pd.DataFrame,
    score: np.ndarray,
    warn: np.ndarray,
    prob: np.ndarray | None,
    persistence_prob: np.ndarray,
    climatology_prob: np.ndarray,
) -> dict[str, float]:
    """All metrics for one model on one set of rows (needs ``label`` and ``pm25_today``)."""
    y = rows["label"].to_numpy().astype(int)
    out = {"rows": len(rows), "positives": int(y.sum())}
    out.update(threshold_metrics(y, warn))
    out.update(ranking_metrics(y, score))
    if prob is not None:
        out["brier"] = brier_score_loss(y, np.clip(prob, 0, 1))
        out["bss_vs_persistence"] = brier_skill(y, prob, persistence_prob)
        out["bss_vs_climatology"] = brier_skill(y, prob, climatology_prob)
    else:
        out.update({"brier": np.nan, "bss_vs_persistence": np.nan, "bss_vs_climatology": np.nan})
    out.update(change_day_metrics(y, warn, rows["pm25_today"].to_numpy()))
    return out


def block_bootstrap_ci(
    rows: pd.DataFrame,
    metric: Callable[[pd.DataFrame], float],
    n_boot: int = 1000,
    block: str = "W",
    level: float = 0.95,
    seed: int = config.SEED,
) -> tuple[float, float, float]:
    """Point estimate and percentile interval, resampling whole calendar blocks.

    ``metric`` receives a resampled copy of ``rows``. Blocks are calendar weeks by
    default and include every site's rows for that week, so within-week and
    cross-site correlation is kept together.
    """
    blocks = rows["date"].dt.to_period(block)
    groups = {key: idx for key, idx in rows.groupby(blocks).groups.items()}
    keys = list(groups)
    rng = np.random.default_rng(seed)
    stats = []
    for _ in range(n_boot):
        picked = rng.choice(len(keys), size=len(keys), replace=True)
        sample = rows.loc[np.concatenate([groups[keys[i]] for i in picked])]
        value = metric(sample)
        if not np.isnan(value):
            stats.append(value)
    alpha = (1 - level) / 2
    low, high = np.quantile(stats, [alpha, 1 - alpha]) if stats else (np.nan, np.nan)
    return float(metric(rows)), float(low), float(high)
