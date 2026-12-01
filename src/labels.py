"""Build the next-day label for every site-day.

Label for (site, D) = 1 when that site's ``pm25_mean`` on D + ``config.HORIZON_DAYS``
is above ``config.PM25_THRESHOLD`` (strictly greater), 0 when it is at or below, and
empty when that day's mean is missing.

Days are matched by calendar date, never by shifting rows: if a day is missing from
the table, shifting would pair D with the wrong "tomorrow".
"""

from __future__ import annotations

import pandas as pd

from src import config

LABEL_COLUMNS = ["site", "date", "target_date", "pm25_target", "label"]


def make_next_day_label(
    daily: pd.DataFrame,
    horizon_days: int = config.HORIZON_DAYS,
    threshold: float = config.PM25_THRESHOLD,
) -> pd.DataFrame:
    """Return one row per input site-day with its target date, target value and label.

    ``label`` is a nullable integer (1, 0 or <NA>). ``date`` and ``target_date`` are
    pandas timestamps. Extra input columns are kept, after the label columns, so
    features from the same table stay aligned.
    """
    required = {"site", "date", "pm25_mean"}
    missing = required.difference(daily.columns)
    if missing:
        raise ValueError(f"daily is missing columns: {sorted(missing)}")
    if horizon_days < 1:
        raise ValueError("horizon_days must be at least 1")

    frame = daily.copy()
    frame["site"] = frame["site"].astype(str)
    frame["date"] = pd.to_datetime(frame["date"])
    if frame.duplicated(["site", "date"]).any():
        raise ValueError("daily has more than one row for some site and date")
    frame["target_date"] = frame["date"] + pd.Timedelta(days=horizon_days)

    targets = frame[["site", "date", "pm25_mean"]].rename(
        columns={"date": "target_date", "pm25_mean": "pm25_target"}
    )
    labelled = frame.merge(targets, on=["site", "target_date"], how="left")
    label = (labelled["pm25_target"] > threshold).astype("Int64")
    labelled["label"] = label.where(labelled["pm25_target"].notna(), pd.NA)

    extra = [c for c in labelled.columns if c not in LABEL_COLUMNS]
    return labelled[LABEL_COLUMNS + extra].sort_values(["site", "date"]).reset_index(drop=True)


def drop_sparse_sites(
    labelled: pd.DataFrame, min_days: int = config.MIN_SITE_LABELLED_DAYS
) -> pd.DataFrame:
    """Keep only sites with at least ``min_days`` labelled days."""
    counts = labelled.loc[labelled["label"].notna()].groupby("site").size()
    keep = counts.index[counts >= min_days]
    return labelled.loc[labelled["site"].isin(keep)].reset_index(drop=True)
