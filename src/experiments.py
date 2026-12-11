"""Pre-registered experiments: docs/experiment_protocol.md (frozen 2 Dec 2026).

Everything here runs on the tuning period only (rows dated before
``config.TEST_START``); ``tuning_table`` drops the test season before anything else
sees it. Challengers are scored on the same monthly folds as M5 and compared with
the current final model by paired week-block bootstrap.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src import config
from src.evaluate import (
    block_bootstrap_ci,
    brier_skill,
    ranking_metrics,
    threshold_for_recall,
    threshold_metrics,
)
from src.features import PM_FEATURES
from src.models import _imputer, climatology_probability, gradient_boosting, logistic_regression
from src.validation import season_split

CROSS_SITE_FEATURES = ["pm25_other_sites_today"]
MEMORY_FEATURES = ["pm25_mean_14d", "pm25_max_3d", "days_since_bad"]
DAYS_SINCE_BAD_CAP = 30

Run = Callable[[pd.DataFrame, pd.DataFrame], np.ndarray]
"""A challenger: (training rows, rows to score) -> probability of a bad day tomorrow."""


# --- Data -------------------------------------------------------------------------

def extra_features(daily: pd.DataFrame, threshold: float = config.PM25_THRESHOLD) -> pd.DataFrame:
    """F1 and F2 features per site-day, from decision-time data only.

    * ``pm25_other_sites_today``: mean ``pm25_to_cutoff`` (before 18:00 today) of the
      other sites. Never their full-day mean.
    * ``pm25_mean_14d``: today so far plus full days D-1 .. D-13 (needs 7 values).
    * ``pm25_max_3d``: highest of today so far, D-1 and D-2.
    * ``days_since_bad``: days since the last full day above the threshold, counting
      D-1 as 1; capped at ``DAYS_SINCE_BAD_CAP`` (also when none is on record).
    """
    d = daily[["site", "date", "pm25_mean", "pm25_to_cutoff"]].copy()
    d["site"] = d["site"].astype(str)
    d["date"] = pd.to_datetime(d["date"])

    by_day = d.groupby("date")["pm25_to_cutoff"]
    other_n = by_day.transform("count") - d["pm25_to_cutoff"].notna()
    other_sum = by_day.transform("sum") - d["pm25_to_cutoff"].fillna(0)
    d["pm25_other_sites_today"] = (other_sum / other_n).where(other_n > 0)

    parts = []
    for site, rows in d.groupby("site"):
        cal = rows.set_index("date").sort_index()
        cal = cal.reindex(pd.date_range(cal.index.min(), cal.index.max(), freq="D"))
        today, full = cal["pm25_to_cutoff"], cal["pm25_mean"]
        window = pd.concat([today] + [full.shift(k) for k in range(1, 14)], axis=1)
        out = pd.DataFrame(index=cal.index)
        out["pm25_mean_14d"] = window.mean(axis=1).where(window.notna().sum(axis=1) >= 7)
        out["pm25_max_3d"] = pd.concat([today, full.shift(1), full.shift(2)], axis=1).max(axis=1)
        bad_dates = pd.Series(cal.index.where(full > threshold), index=cal.index)
        last_bad = bad_dates.shift(1).ffill()  # latest bad full day up to D-1
        since = (cal.index.to_series() - last_bad).dt.days
        out["days_since_bad"] = since.clip(upper=DAYS_SINCE_BAD_CAP).fillna(DAYS_SINCE_BAD_CAP)
        out["site"] = site
        parts.append(out.loc[out.index.isin(rows["date"])].rename_axis("date").reset_index())
    extra = pd.concat(parts, ignore_index=True)
    return d[["site", "date", *CROSS_SITE_FEATURES]].merge(extra, on=["site", "date"])


def tuning_table(table: pd.DataFrame, daily: pd.DataFrame) -> pd.DataFrame:
    """Train + validation rows (test season dropped first) with the extra features."""
    table = table.loc[pd.to_datetime(table["date"]) < pd.Timestamp(config.TEST_START)]
    splits = season_split(table)
    tuning = pd.concat([splits["train"], splits["validation"]], ignore_index=True)
    tuning["site"] = tuning["site"].astype(str)
    return tuning.merge(extra_features(daily), on=["site", "date"], how="left")


# --- Challengers ------------------------------------------------------------------

def current_model(features: list[str] = PM_FEATURES, weight: Callable | None = None) -> Run:
    """The current final model (LR, C=0.1, no class weights), optionally reweighted."""
    def run(train, test):
        model = logistic_regression(C=0.1, class_weight=None)
        w = None if weight is None else weight(train)
        model.fit(train[features], train["label"].astype(int), logisticregression__sample_weight=w)
        return model.predict_proba(test[features])[:, 1]
    return run


def onset_weight(train: pd.DataFrame, factor: float = 3.0) -> np.ndarray:
    """M2: clean-today rows count ``factor`` times."""
    return np.where(train["pm25_today"] <= config.PM25_THRESHOLD, factor, 1.0)


def recency_weight(train: pd.DataFrame, half_life_days: float = 180.0) -> np.ndarray:
    """M3: a row loses half its weight every ``half_life_days`` before the fold's last day."""
    age = (train["date"].max() - train["date"]).dt.days.to_numpy()
    return 0.5 ** (age / half_life_days)


def boosting(features: list[str] = PM_FEATURES, monotonic: bool = False) -> Run:
    """M5 (and half of M4): M5's best boosting settings; optionally monotonic in every input."""
    def run(train, test):
        if monotonic:
            model = HistGradientBoostingClassifier(
                learning_rate=0.05, max_depth=2, max_iter=100, l2_regularization=1.0,
                early_stopping=False, monotonic_cst=[1] * len(features),
                random_state=config.SEED)
        else:
            model = gradient_boosting(max_depth=2, max_iter=100, class_weight=None)
        model.fit(train[features], train["label"].astype(int))
        return model.predict_proba(test[features])[:, 1]
    return run


def neural_net(hidden: tuple[int, ...], features: list[str] = PM_FEATURES,
               alpha: float = 0.01, seeds: tuple[int, ...] = (0, 1, 2, 3, 4)) -> Run:
    """Round 3 (N1, N2): a small multi-layer perceptron, averaged over several seeds.

    Same preprocessing as the current model (median fill with "was missing" flags, then
    scaling), fitted on the fold's training rows only. No early stopping: it would hold
    out a random slice of days, not a time-ordered one.
    """
    def run(train, test):
        probs = []
        for seed in seeds:
            model = make_pipeline(
                _imputer(), StandardScaler(),
                MLPClassifier(hidden_layer_sizes=hidden, activation="relu", solver="adam",
                              alpha=alpha, max_iter=2000, random_state=seed))
            model.fit(train[features], train["label"].astype(int))
            probs.append(model.predict_proba(test[features])[:, 1])
        return np.mean(probs, axis=0)
    return run


def ensemble(*runs: Run) -> Run:
    """M4: mean of the members' probabilities."""
    return lambda train, test: np.mean([r(train, test) for r in runs], axis=0)


class LogNormalRegression:
    """M1: ridge regression on log(1 + PM2.5 tomorrow), residuals taken as normal.

    P(bad) = P(log1p(Y) > log1p(35)) = 1 - Phi((log1p(35) - mu) / sd), where mu is
    the predicted log level and sd the spread of the training residuals (degrees of
    freedom corrected for the fitted coefficients).
    """

    def __init__(self, threshold: float = config.PM25_THRESHOLD, alpha: float = 1.0):
        self.cut = np.log1p(threshold)
        self.pipe = make_pipeline(_imputer(), StandardScaler(), Ridge(alpha=alpha))

    def fit(self, X: pd.DataFrame, level: pd.Series) -> "LogNormalRegression":
        y = np.log1p(np.clip(level.to_numpy(dtype=float), 0, None))
        self.pipe.fit(X, y)
        resid = y - self.pipe.predict(X)
        self.sd = float(np.sqrt(np.sum(resid**2) / max(len(y) - X.shape[1] - 1, 1)))
        return self

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        p = 1 - norm.cdf((self.cut - self.pipe.predict(X)) / self.sd)
        return np.column_stack([1 - p, p])


def lognormal(features: list[str] = PM_FEATURES) -> Run:
    def run(train, test):
        rows = train.loc[train["pm25_target"].notna()]
        model = LogNormalRegression().fit(rows[features], rows["pm25_target"])
        return model.predict_proba(test[features])[:, 1]
    return run


# --- Scoring ----------------------------------------------------------------------

def out_of_fold(run: Run, tuning: pd.DataFrame, folds, extra_train: pd.DataFrame | None = None,
                ) -> pd.DataFrame:
    """Pooled predictions over the folds, on rows where today's PM2.5 so far is known.

    ``extra_train`` (T1) is added to every fold's training rows; it must be dated
    before every scored day. Climatology always comes from the tuning rows, so the
    reference is the same for every challenger.
    """
    parts = []
    for fold in folds:
        train, test = tuning.loc[fold.train_index], tuning.loc[fold.test_index]
        test = test.loc[test["pm25_today"].notna()]
        if test.empty:
            continue
        fit_rows = train if extra_train is None else pd.concat([extra_train, train], ignore_index=True)
        part = test[["site", "date", "label", "pm25_today"]].copy()
        part["prob"] = run(fit_rows, test)
        part["score"] = part["prob"]
        part["climatology"] = climatology_probability(train, test).to_numpy()
        part["fold"] = fold.test_start.strftime("%Y-%m")
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


def random_split_predictions(run: Run, tuning: pd.DataFrame, n_splits: int = 5) -> pd.DataFrame:
    """L1 (leakage demo): shuffled K-fold over all tuning rows. Never a valid estimate."""
    out = tuning[["site", "date", "label", "pm25_today"]].copy()
    out["prob"] = np.nan
    for train_idx, test_idx in KFold(n_splits, shuffle=True, random_state=config.SEED).split(tuning):
        out.loc[out.index[test_idx], "prob"] = run(tuning.iloc[train_idx], tuning.iloc[test_idx])
    out["score"] = out["prob"]
    return out


def _clean_pr_auc(s: pd.DataFrame, col: str) -> float:
    clean = s.loc[s["pm25_today"] <= config.PM25_THRESHOLD]
    return ranking_metrics(clean["label"].astype(int), clean[col])["pr_auc"]


def _persistence(s: pd.DataFrame) -> np.ndarray:
    return (s["pm25_today"] > config.PM25_THRESHOLD).astype(float).to_numpy()


METRICS = {
    "A_pr_auc": lambda s, c: ranking_metrics(s["label"].astype(int), s[c])["pr_auc"],
    "B_bss_vs_persistence": lambda s, c: brier_skill(s["label"].astype(int), s[c].to_numpy(),
                                                     _persistence(s)),
    "C_pr_auc_clean_today": _clean_pr_auc,
}


def paired_vs_current(current: pd.DataFrame, challenger: pd.DataFrame, level: float,
                      n_boot: int = 4000) -> pd.DataFrame:
    """Challenger minus current on metrics A, B, C, with paired week-block intervals."""
    merged = current.merge(challenger[["site", "date", "prob"]], on=["site", "date"],
                           suffixes=("_cur", "_ch"))
    rows = []
    for name, metric in METRICS.items():
        est, low, high = block_bootstrap_ci(
            merged, lambda s, m=metric: m(s, "prob_ch") - m(s, "prob_cur"),
            n_boot=n_boot, level=level)
        rows.append({"metric": name, "difference": est, "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def adopted(paired: pd.DataFrame, max_worse: float = 0.01) -> bool:
    """The protocol's rule: one interval above zero, no other estimate worse by > max_worse."""
    above = paired["ci_low"] > 0
    return bool(above.any() and (paired["difference"] >= -max_worse).all())


def headline(preds: pd.DataFrame) -> dict:
    """The three protocol metrics (A, B, C) for one set of pooled predictions."""
    # Ranking metrics use ``score`` (the naive rule ranks by today's PM2.5, not its 0/1
    # warning); the Brier skill uses ``prob``. For models the two are the same.
    y = preds["label"].astype(int).to_numpy()
    return {"rows": len(preds), "positives": int(y.sum()),
            **{k: m(preds, "prob" if k.startswith("B") else "score") for k, m in METRICS.items()}}


# --- Diagnostics ------------------------------------------------------------------

def onset_separation(tuning: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """D1: on clean-today rows, each feature's ROC-AUC for "bad tomorrow" on its own."""
    clean = tuning.loc[tuning["pm25_today"] <= config.PM25_THRESHOLD]
    records = []
    for col in columns:
        rows = clean.loc[clean[col].notna()]
        y = rows["label"].astype(int)
        auc = ranking_metrics(y, rows[col])["roc_auc"] if y.nunique() == 2 else np.nan
        records.append({"feature": col, "rows": len(rows), "onset_days": int(y.sum()),
                        "roc_auc": auc, "separation": abs(auc - 0.5) if pd.notna(auc) else np.nan})
    return pd.DataFrame(records).sort_values("separation", ascending=False)


def threshold_by_month(preds: pd.DataFrame, threshold: float) -> pd.DataFrame:
    """D2: recall and precision at a fixed threshold, per fold month and season group."""
    p = preds.assign(warn=preds["prob"] >= threshold,
                     season=np.where(preds["date"].dt.month.isin(config.HARMATTAN_MONTHS),
                                     "Harmattan", "other months"))
    records = []
    for key, g in [(("all", "all"), p)] + list(p.groupby(["season", "fold"])) + [
            ((s, "all"), g) for s, g in p.groupby("season")]:
        y = g["label"].astype(int).to_numpy()
        m = threshold_metrics(y, g["warn"].to_numpy())
        records.append({"season": key[0], "fold": key[1], "rows": len(g), "positives": int(y.sum()),
                        "base_rate": y.mean(), "warnings": int(g["warn"].sum()), **m})
    return pd.DataFrame(records)


def recall_targets(preds: pd.DataFrame, targets=(0.70, 0.75, 0.80, 0.85, 0.90)) -> pd.DataFrame:
    """D3: the threshold reaching each recall target on the pooled folds, and its cost."""
    y, prob = preds["label"].astype(int).to_numpy(), preds["prob"].to_numpy()
    records = []
    for t in targets:
        cut = threshold_for_recall(y, prob, t)
        warn = prob >= cut
        m = threshold_metrics(y, warn)
        caught = int((warn & (y == 1)).sum())
        false_alarms = int((warn & (y == 0)).sum())
        records.append({"recall_target": t, "threshold": cut, **m, "caught": caught,
                        "missed": int(y.sum()) - caught, "false_alarms": false_alarms,
                        "false_alarms_per_catch": false_alarms / max(caught, 1)})
    return pd.DataFrame(records)
