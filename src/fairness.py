"""Fairness review helpers (E2-E4): results by site and season, a per-site threshold
mitigation, and sensor coverage.

Inputs are the prediction tables the modelling code already writes, so nothing here
re-fits a model or looks at the test season in a new way except :func:`apply_site_thresholds`,
whose rule is fixed on validation folds first (see ``scripts/make_fairness.py``).
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from src import config
from src.evaluate import threshold_for_recall

METHODS = {"final model": "model_warn", "naive rule": "naive_warn"}
"""Warning columns in ``reports/test_predictions.csv`` (written by ``src/final.py``)."""

EARTH_RADIUS_KM = 6371.0


# --- E3: disaggregated results -----------------------------------------------------------

def wilson_interval(successes: int, trials: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion such as recall (caught / unhealthy days).

    Better than the normal approximation when there are few trials or the proportion is
    0 or 1, which is exactly the per-site case. Returns (nan, nan) when ``trials`` is 0.
    """
    if trials == 0:
        return (math.nan, math.nan)
    p = successes / trials
    denom = 1 + z**2 / trials
    centre = (p + z**2 / (2 * trials)) / denom
    half = z * math.sqrt(p * (1 - p) / trials + z**2 / (4 * trials**2)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def group_metrics(label: pd.Series, warn: pd.Series) -> dict:
    """Counts and rates for one group: what a user would see, day by day."""
    y = np.asarray(label).astype(int)
    w = np.asarray(warn).astype(int)
    caught = int(((y == 1) & (w == 1)).sum())
    positives = int(y.sum())
    warned = int(w.sum())
    low, high = wilson_interval(caught, positives)
    return {
        "rows": len(y),
        "positives": positives,
        "warnings": warned,
        "caught": caught,
        "missed": positives - caught,
        "false_alarms": warned - caught,
        "recall": caught / positives if positives else math.nan,
        "recall_ci_low": low,
        "recall_ci_high": high,
        "precision": caught / warned if warned else math.nan,
        "warning_rate": warned / len(y) if len(y) else math.nan,
    }


def season_period(dates: pd.Series) -> pd.Series:
    """"Harmattan" for months in ``config.HARMATTAN_MONTHS``, else "other months"."""
    months = pd.to_datetime(dates).dt.month
    return np.where(months.isin(config.HARMATTAN_MONTHS), "Harmattan", "other months")


def disaggregate(
    preds: pd.DataFrame,
    methods: dict[str, str] = METHODS,
    split: str = "test 2025/26",
) -> pd.DataFrame:
    """Results overall, by site, by season period, and by site x period, for each method.

    ``preds`` needs ``site``, ``date``, ``label`` and one 0/1 warning column per method.
    """
    frame = preds.copy()
    frame["period"] = season_period(frame["date"])
    groups = [("all", "all", frame)]
    groups += [(site, "all", g) for site, g in frame.groupby("site")]
    groups += [("all", period, g) for period, g in frame.groupby("period")]
    groups += [(site, period, g) for (site, period), g in frame.groupby(["site", "period"])]

    records = []
    for site, period, g in groups:
        for method, column in methods.items():
            records.append({"split": split, "site": site, "period": period, "method": method,
                            **group_metrics(g["label"], g[column])})
    return flag_groups(pd.DataFrame(records))


def add_unscored_bad_days(table: pd.DataFrame, split_summary: pd.DataFrame) -> pd.DataFrame:
    """Add the test-season bad days that got no prediction at all.

    The model only scores days with a reading before 18:00 on day D, so ``positives`` in
    ``disaggregate`` leaves out bad days without one. A school gets no warning on those days
    either. ``split_summary`` (``reports/split_summary.csv``) counts every labelled day per
    site, so for each test-season row with ``period == "all"`` this adds:

    * ``labelled_positives``: every labelled bad day in the group;
    * ``unscored_positives``: bad days with no prediction (labelled minus scored);
    * ``recall_all_bad_days``: caught / labelled, counting unscored bad days as missed.
    """
    labelled = (split_summary.loc[split_summary["split"] == "test"]
                .set_index("site")["positives"])
    out = table.copy()
    rows = out["split"].str.startswith("test") & (out["period"] == "all")
    out["labelled_positives"] = np.where(rows, out["site"].map(labelled), np.nan)
    out["unscored_positives"] = out["labelled_positives"] - out["positives"]
    out["recall_all_bad_days"] = out["caught"] / out["labelled_positives"]
    return out


def flag_groups(
    table: pd.DataFrame,
    min_positives: int = config.FAIRNESS_MIN_POSITIVES,
    recall_gap: float = config.FAIRNESS_RECALL_GAP,
) -> pd.DataFrame:
    """Add ``few_positives`` and ``much_worse_recall`` flags, comparing within split + method."""
    out = table.copy()
    overall = (out.loc[(out["site"] == "all") & (out["period"] == "all")]
               .set_index(["split", "method"])["recall"])
    reference = [overall.get((s, m), math.nan) for s, m in zip(out["split"], out["method"])]
    out["overall_recall"] = reference
    out["few_positives"] = out["positives"] < min_positives
    out["much_worse_recall"] = (out["overall_recall"] - out["recall"]) >= recall_gap
    return out


# --- E3: mitigation, a per-site threshold chosen on validation folds ----------------------

def site_thresholds(
    cv_preds: pd.DataFrame,
    recall_target: float = config.RECALL_TARGET,
    min_positives: int = config.SITE_THRESHOLD_MIN_POSITIVES,
    prob_column: str = "prob",
) -> pd.DataFrame:
    """One probability threshold per site, each reaching ``recall_target`` on that site's
    validation-fold predictions.

    Uses the same rule as the shared threshold (``src.evaluate.threshold_for_recall``), so the
    only change is that each site gets its own. A site with fewer than ``min_positives``
    unhealthy days keeps the shared threshold (``source`` says which was used).
    """
    y_all = cv_preds["label"].astype(int).to_numpy()
    shared = threshold_for_recall(y_all, cv_preds[prob_column].to_numpy(), recall_target)
    rows = []
    for site, g in cv_preds.groupby("site"):
        positives = int(g["label"].astype(int).sum())
        if positives >= min_positives:
            cut = threshold_for_recall(g["label"].astype(int).to_numpy(),
                                       g[prob_column].to_numpy(), recall_target)
            source = "own"
        else:
            cut, source = shared, "shared (too few unhealthy days)"
        rows.append({"site": site, "cv_rows": len(g), "cv_positives": positives,
                     "threshold": float(cut), "source": source, "shared_threshold": float(shared)})
    return pd.DataFrame(rows)


def apply_site_thresholds(
    preds: pd.DataFrame,
    thresholds: pd.DataFrame,
    default: float,
    prob_column: str = "model_prob",
) -> pd.Series:
    """0/1 warnings using each row's site threshold; sites not in ``thresholds`` use ``default``."""
    cut = preds["site"].map(thresholds.set_index("site")["threshold"]).fillna(default)
    return (preds[prob_column] >= cut).astype(int)


# --- E2: sensor coverage -----------------------------------------------------------------

def parse_position(site: str) -> tuple[float, float]:
    """Latitude and longitude from a position site name such as ``"5.651_-0.186"``."""
    lat, lon = str(site).split("_", 1)
    return float(lat), float(lon)


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in km (works on scalars or numpy arrays)."""
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def sensor_summary(completeness: pd.DataFrame, sites: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per sensor id with PM2.5 data: months, days with data, and position if known.

    ``completeness`` is ``reports/data_completeness.csv`` (``scripts/assess_data.py``).
    ``sites`` is ``data/processed/sites.csv`` when the data has been built; without it the
    position columns are empty.
    """
    pm = completeness.loc[completeness["p2_rows"] > 0]
    out = (pm.groupby("sensor_id")
           .agg(first_month=("month", "min"), last_month=("month", "max"),
                months_with_pm25=("month", "nunique"), days_with_pm25=("days_with_p2", "sum"),
                expected_days=("expected_days", "sum"))
           .reset_index())
    out["day_coverage"] = out["days_with_pm25"] / out["expected_days"]
    if sites is not None and not sites.empty:
        keep = [c for c in ("site", "lat", "lon", "colocation_group") if c in sites.columns]
        positions = sites[keep].copy()
        positions["sensor_id"] = pd.to_numeric(positions["site"], errors="coerce")
        out = out.merge(positions.drop(columns="site").drop_duplicates("sensor_id"),
                        on="sensor_id", how="left")
    else:
        out["lat"], out["lon"], out["colocation_group"] = np.nan, np.nan, None
    return out

