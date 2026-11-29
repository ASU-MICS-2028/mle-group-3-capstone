"""Load immutable sensors.AFRICA files and create local daily PM2.5 tables."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from src import config

RAW_COLUMNS = {
    "sensor_id",
    "location",
    "timestamp",
    "value_type",
    "value",
}


def _prepare_readings(frame: pd.DataFrame, source: str | Path) -> pd.DataFrame:
    missing = RAW_COLUMNS.difference(frame.columns)
    if missing:
        raise ValueError(f"{source} is missing required columns: {sorted(missing)}")
    readings = frame.loc[
        frame["value_type"].astype("string").str.upper() == config.PM25_VALUE_TYPE
    ].copy()
    readings["pm25"] = pd.to_numeric(readings["value"], errors="coerce")
    readings = readings.loc[
        readings["pm25"].notna() & np.isfinite(readings["pm25"]) & (readings["pm25"] >= 0)
    ].copy()
    readings["timestamp"] = pd.to_datetime(readings["timestamp"], utc=True, errors="coerce")
    readings = readings.loc[readings["timestamp"].notna()].copy()
    readings["timestamp"] = readings["timestamp"].dt.tz_convert(config.TIMEZONE)
    readings["site"] = readings["sensor_id"].astype("string")
    readings["date"] = readings["timestamp"].dt.date
    readings["hour"] = readings["timestamp"].dt.floor("h")
    return readings[["site", "location", "timestamp", "date", "hour", "pm25"]]


def load_raw(paths: Iterable[str | Path]) -> pd.DataFrame:
    """Read P2 readings from one or more semicolon-separated archive files.

    Raw files are never modified. Timestamps are converted from their source
    timezone to Africa/Accra before dates are assigned.
    """
    frames = []
    for path in paths:
        frame = pd.read_csv(path, sep=";", low_memory=False)
        frames.append(_prepare_readings(frame, path))
    if not frames:
        raise ValueError("At least one raw CSV path is required")
    return pd.concat(frames, ignore_index=True)


def _complete_daily(observed: pd.DataFrame, min_hours: int) -> pd.DataFrame:
    if observed.empty:
        return pd.DataFrame(columns=["site", "date", "pm25_mean", "n_readings", "n_hours"])
    completed = []
    for site, site_rows in observed.groupby("site", sort=False):
        start = pd.Timestamp(site_rows["date"].min())
        end = pd.Timestamp(site_rows["date"].max())
        calendar = pd.DataFrame({"date": pd.date_range(start, end, freq="D").date})
        calendar["site"] = site
        daily = calendar.merge(site_rows, on=["site", "date"], how="left")
        daily["n_readings"] = daily["n_readings"].fillna(0).astype(int)
        daily["n_hours"] = daily["n_hours"].fillna(0).astype(int)
        daily.loc[daily["n_hours"] < min_hours, "pm25_mean"] = float("nan")
        completed.append(daily)
    return pd.concat(completed, ignore_index=True)[
        ["site", "date", "pm25_mean", "n_readings", "n_hours"]
    ]


def daily_aggregate(
    readings: pd.DataFrame, min_hours: int = config.DAILY_MIN_HOURS
) -> pd.DataFrame:
    """Return one row per sensor-day, blanking means below the coverage rule.

    Coverage is counted as distinct observed local hours so a high-frequency
    sensor cannot satisfy the daily minimum using one short burst.
    """
    if min_hours < 1 or min_hours > 24:
        raise ValueError("min_hours must be between 1 and 24")
    required = {"site", "date", "hour", "pm25"}
    missing = required.difference(readings.columns)
    if missing:
        raise ValueError(f"readings is missing required columns: {sorted(missing)}")
    if readings.empty:
        return pd.DataFrame(columns=["site", "date", "pm25_mean", "n_readings", "n_hours"])

    observed = readings.groupby(["site", "date"], as_index=False).agg(
        pm25_mean=("pm25", "mean"),
        n_readings=("pm25", "count"),
        n_hours=("hour", "nunique"),
    )
    return _complete_daily(observed, min_hours)


def build_daily_file(
    raw_paths: Iterable[str | Path],
    output_path: str | Path | None = None,
    min_hours: int = config.DAILY_MIN_HOURS,
) -> pd.DataFrame:
    """Build and optionally write the shared daily PM2.5 data contract."""
    if min_hours < 1 or min_hours > 24:
        raise ValueError("min_hours must be between 1 and 24")
    paths = list(raw_paths)
    if not paths:
        raise ValueError("At least one raw CSV path is required")

    # Reduce each raw chunk to site-hour summaries before combining months.
    # This keeps the full multi-gigabyte archive out of memory.
    hourly_parts = []
    columns = sorted(RAW_COLUMNS)
    for path in paths:
        for chunk in pd.read_csv(
            path, sep=";", usecols=columns, chunksize=250_000, low_memory=False
        ):
            readings = _prepare_readings(chunk, path)
            if readings.empty:
                continue
            hourly_parts.append(
                readings.groupby(["site", "date", "hour"], as_index=False).agg(
                    total=("pm25", "sum"), n_readings=("pm25", "count")
                )
            )
    if hourly_parts:
        hourly = (
            pd.concat(hourly_parts, ignore_index=True)
            .groupby(["site", "date", "hour"], as_index=False)
            .agg(total=("total", "sum"), n_readings=("n_readings", "sum"))
        )
        observed = hourly.groupby(["site", "date"], as_index=False).agg(
            total=("total", "sum"), n_readings=("n_readings", "sum"), n_hours=("hour", "nunique")
        )
        observed["pm25_mean"] = observed["total"] / observed["n_readings"]
        daily = _complete_daily(observed, min_hours)
    else:
        daily = _complete_daily(pd.DataFrame(), min_hours)
    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        daily.to_csv(path, index=False, date_format="%Y-%m-%d")
    return daily
