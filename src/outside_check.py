"""The outside check at the Breathe Accra sites (rules: docs/breathe_accra_check.md).

The saved model is run unchanged on sites it never saw, beside the simple rule
(warn when today's PM2.5 before 18:00 is above 35).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src import config
from src.data import _prepare_readings, daily_aggregate
from src.features import make_features
from src.labels import make_next_day_label
from src.openaq import to_raw_columns


def daily_from_openaq(paths) -> pd.DataFrame:
    """Archive files to the daily table, through the listed src.data steps only."""
    return daily_aggregate(_prepare_readings(to_raw_columns(paths), "openaq archive"))


def scored_rows(daily: pd.DataFrame, model, meta: dict) -> pd.DataFrame:
    """Evenings with a label and a reading before the cut-off, with both warnings."""
    labelled = make_next_day_label(daily)[["site", "date", "target_date", "label"]]
    rows = labelled.merge(make_features(daily), on=["site", "date"], how="left")
    rows = rows.loc[rows["label"].notna() & rows["pm25_today"].notna()].reset_index(drop=True)
    rows["label"] = rows["label"].astype(int)
    rows["model_prob"] = model.predict_proba(rows[meta["features"]])[:, 1]
    rows["model_warn"] = (rows["model_prob"] >= meta["threshold"]).astype(int)
    rows["naive_warn"] = (rows["pm25_today"] > config.PM25_THRESHOLD).astype(int)
    return rows


def period(rows: pd.DataFrame, name: str) -> pd.DataFrame:
    """Main: from TEST_START. Context: 20 Aug 2024 up to it, next day also before it."""
    start = pd.Timestamp(config.TEST_START)
    if name == "main":
        keep = rows["date"] >= start
    else:
        keep = (rows["date"] >= "2024-08-20") & (rows["target_date"] < start)
    return rows.loc[keep].reset_index(drop=True)


def counts(y, warn) -> dict:
    y, warn = np.asarray(y).astype(int), np.asarray(warn).astype(int)
    caught, alarms = int((y & warn).sum()), int(((1 - y) & warn).sum())
    bad = int(y.sum())
    return {"evenings": len(y), "bad_days": bad, "caught": caught, "missed": bad - caught,
            "false_alarms": alarms, "recall": caught / bad if bad else np.nan,
            "precision": caught / (caught + alarms) if caught + alarms else np.nan}


def site_table(rows: pd.DataFrame, min_evenings: int = config.MIN_SITE_LABELLED_DAYS,
               min_bad: int = config.FAIRNESS_MIN_POSITIVES) -> pd.DataFrame:
    """Per site and pooled; recall withheld below either bar (counts still shown)."""
    groups = [(s, g) for s, g in rows.groupby("site")] + [("pooled", rows)]
    out = []
    for site, g in groups:
        for method, col in [("model", "model_warn"), ("simple rule", "naive_warn")]:
            c = counts(g["label"], g[col])
            c["below_bar"] = c["evenings"] < min_evenings or c["bad_days"] < min_bad
            if c["below_bar"]:
                c["recall"] = np.nan
            out.append({"site": site, "method": method, **c})
    return pd.DataFrame(out)


def compare_instruments(ours: pd.DataFrame, theirs: pd.DataFrame) -> dict:
    """Two daily tables (date, pm25_mean): shared days, ratio of means, r, share above 35."""
    both = ours.merge(theirs, on="date", suffixes=("_ours", "_theirs")).dropna(
        subset=["pm25_mean_ours", "pm25_mean_theirs"])
    a, b = both["pm25_mean_ours"], both["pm25_mean_theirs"]
    return {"shared_days": len(both), "mean_ours": a.mean(), "mean_theirs": b.mean(),
            "ratio_theirs_to_ours": b.mean() / a.mean(), "correlation": a.corr(b),
            "share_above_35_ours": (a > config.PM25_THRESHOLD).mean(),
            "share_above_35_theirs": (b > config.PM25_THRESHOLD).mean()}
