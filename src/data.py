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
    "lat",
    "lon",
    "timestamp",
    "value_type",
    "value",
}

# Coordinates are rounded to this many decimals (about 100 m) to decide whether
# two sensors sit at the same place.
COLOCATION_DECIMALS = 3


def _prepare_readings(
    frame: pd.DataFrame, source: str | Path, max_valid: float = config.PM25_MAX_VALID
) -> pd.DataFrame:
    """Keep valid PM2.5 readings.

    Rules: value type is P2; the value is numeric and finite; 0 <= value <=
    ``max_valid`` (``config.PM25_MAX_VALID``, the sensor's effective range); the
    timestamp parses. Timestamps are converted to Accra time before the date is set.
    """
    missing = RAW_COLUMNS.difference(frame.columns)
    if missing:
        raise ValueError(f"{source} is missing required columns: {sorted(missing)}")
    readings = frame.loc[
        frame["value_type"].astype("string").str.upper() == config.PM25_VALUE_TYPE
    ].copy()
    readings["pm25"] = pd.to_numeric(readings["value"], errors="coerce")
    readings = readings.loc[
        readings["pm25"].notna()
        & np.isfinite(readings["pm25"])
        & (readings["pm25"] >= 0)
        & (readings["pm25"] <= max_valid)
    ].copy()
    readings["timestamp"] = pd.to_datetime(readings["timestamp"], utc=True, errors="coerce")
    readings = readings.loc[readings["timestamp"].notna()].copy()
    readings["timestamp"] = readings["timestamp"].dt.tz_convert(config.TIMEZONE)
    readings["site"] = readings["sensor_id"].astype("string")
    readings["date"] = readings["timestamp"].dt.date
    readings["hour"] = readings["timestamp"].dt.floor("h")
    readings["lat"] = pd.to_numeric(readings["lat"], errors="coerce")
    readings["lon"] = pd.to_numeric(readings["lon"], errors="coerce")
    return readings[["site", "location", "lat", "lon", "timestamp", "date", "hour", "pm25"]]


def site_metadata(readings: pd.DataFrame) -> pd.DataFrame:
    """Return one row per site with its location id, coordinates and co-location group.

    Sites whose coordinates match after rounding to ``COLOCATION_DECIMALS`` share a
    ``colocation_group`` named after their ids joined with "+" (e.g. "4827+4829").
    A site on its own keeps its id as the group name. If a site reports more than
    one position, the most common one is used.
    """
    required = {"site", "location", "lat", "lon"}
    missing = required.difference(readings.columns)
    if missing:
        raise ValueError(f"readings is missing required columns: {sorted(missing)}")
    columns = ["site", "location", "lat", "lon", "colocation_group"]
    if readings.empty:
        return pd.DataFrame(columns=columns)
    counted = (
        readings.groupby(["site", "location", "lat", "lon"], dropna=False)
        .size()
        .reset_index(name="n")
        .sort_values(["site", "n"], ascending=[True, False])
    )
    sites = counted.drop_duplicates("site").drop(columns="n").reset_index(drop=True)
    key = (
        sites["lat"].round(COLOCATION_DECIMALS).astype(str)
        + ","
        + sites["lon"].round(COLOCATION_DECIMALS).astype(str)
    )
    names = sites.groupby(key)["site"].transform(lambda s: "+".join(sorted(s.astype(str))))
    sites["colocation_group"] = names
    return sites[columns].sort_values("site").reset_index(drop=True)


def merge_colocated(daily: pd.DataFrame, sites: pd.DataFrame) -> pd.DataFrame:
    """Average co-located sensors into one row per co-location group and day.

    ``pm25_mean`` is the mean of the sensors' valid daily means (empty only when no
    sensor in the group has a valid mean that day). ``n_readings`` is summed and
    ``n_hours`` is the best coverage among the group's sensors. ``site`` becomes the
    group name, so a sensor with no neighbour keeps its own id.
    """
    groups = sites.set_index(sites["site"].astype(str))["colocation_group"]
    unknown = set(daily["site"].astype(str)).difference(groups.index)
    if unknown:
        raise ValueError(f"sites has no row for: {sorted(unknown)}")
    merged = daily.assign(site=daily["site"].astype(str).map(groups))
    out = merged.groupby(["site", "date"], as_index=False).agg(
        pm25_mean=("pm25_mean", "mean"),
        n_readings=("n_readings", "sum"),
        n_hours=("n_hours", "max"),
    )
    return out.sort_values(["site", "date"]).reset_index(drop=True)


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
    merge_sites: bool = config.MERGE_COLOCATED_SENSORS,
    sites_path: str | Path | None = None,
) -> pd.DataFrame:
    """Build and optionally write the shared daily PM2.5 data contract.

    ``sites_path`` (default: ``sites.csv`` next to ``output_path``) receives one row
    per sensor with its coordinates and co-location group. With ``merge_sites``,
    co-located sensors are averaged into one site (see ``merge_colocated``).
    """
    if min_hours < 1 or min_hours > 24:
        raise ValueError("min_hours must be between 1 and 24")
    paths = list(raw_paths)
    if not paths:
        raise ValueError("At least one raw CSV path is required")

    # Reduce each raw chunk to site-hour summaries before combining months.
    # This keeps the full multi-gigabyte archive out of memory.
    hourly_parts = []
    site_parts = []
    columns = sorted(RAW_COLUMNS)
    for path in paths:
        for chunk in pd.read_csv(
            path, sep=";", usecols=columns, chunksize=250_000, low_memory=False
        ):
            readings = _prepare_readings(chunk, path)
            if readings.empty:
                continue
            site_parts.append(
                readings.groupby(["site", "location", "lat", "lon"], dropna=False)
                .size()
                .reset_index(name="n")
            )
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

    if site_parts:
        counts = (
            pd.concat(site_parts, ignore_index=True)
            .groupby(["site", "location", "lat", "lon"], dropna=False, as_index=False)["n"]
            .sum()
        )
        # Most common position per site, weighted by reading counts across chunks.
        best = counts.sort_values(["site", "n"], ascending=[True, False]).drop_duplicates("site")
        sites = site_metadata(best.drop(columns="n"))
    else:
        sites = site_metadata(pd.DataFrame(columns=["site", "location", "lat", "lon"]))
    if merge_sites and not daily.empty:
        daily = merge_colocated(daily, sites)

    if output_path is not None:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        daily.to_csv(path, index=False, date_format="%Y-%m-%d")
        if sites_path is None:
            sites_path = path.parent / "sites.csv"
    if sites_path is not None:
        sites_file = Path(sites_path)
        sites_file.parent.mkdir(parents=True, exist_ok=True)
        sites.to_csv(sites_file, index=False)
    return daily
