"""Load immutable sensors.AFRICA files and create local daily PM2.5 tables.

The daily table has the shared contract columns first (``config.DAILY_COLUMNS``:
``site, date, pm25_mean``), then quality counts, then "decision-time" columns that
only use readings taken before ``config.DECISION_HOUR`` on that day. Those are the
values a user deciding in the evening of day D can actually know; the full-day
``pm25_mean`` for day D is only known after midnight (see docs/leakage_check.md).
"""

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

COUNT_COLUMNS = ["n_readings", "n_hours", "n_hours_to_cutoff"]
CUTOFF_COLUMNS = ["pm25_to_cutoff", "pm25_last6h", "pm25_peak_hour"]
DAILY_OUTPUT_COLUMNS = ["site", "date", "pm25_mean", *COUNT_COLUMNS, *CUTOFF_COLUMNS]
VALUE_COLUMNS = ["pm25_mean", *CUTOFF_COLUMNS]
# Internal per-day statistics used by the sensor fault checks, then dropped.
QC_STAT_COLUMNS = ["zero_share", "hour_std", "zero_share_to_cutoff", "hour_std_to_cutoff"]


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


# --- Daily aggregation ---------------------------------------------------------


def _summarise_hours(hourly: pd.DataFrame, decision_hour: int) -> pd.DataFrame:
    """Turn site-date-hour sums into one row per site-date.

    ``hourly`` has ``site, date, hour, total, n_readings, n_zero`` where ``total`` is
    the sum of readings in that hour and ``n_zero`` counts readings of exactly 0.
    Full-day values use every hour; cut-off values use only hours that start before
    ``decision_hour`` local time. Fault-check statistics are computed the same way,
    so a cut-off value is never judged using readings taken after the cut-off.
    """
    hourly = hourly.copy()
    if "n_zero" not in hourly.columns:
        hourly["n_zero"] = 0
    hourly["hour_mean"] = hourly["total"] / hourly["n_readings"]
    hour_of_day = pd.to_datetime(hourly["hour"]).dt.hour
    before = hourly.loc[hour_of_day < decision_hour]
    last6 = hourly.loc[(hour_of_day >= decision_hour - 6) & (hour_of_day < decision_hour)]

    keys = ["site", "date"]
    full = hourly.groupby(keys, as_index=False).agg(
        total=("total", "sum"),
        n_readings=("n_readings", "sum"),
        n_hours=("hour", "nunique"),
        n_zero=("n_zero", "sum"),
        hour_std=("hour_mean", lambda s: s.std(ddof=0)),
    )
    full["pm25_mean"] = full["total"] / full["n_readings"]
    full["zero_share"] = full["n_zero"] / full["n_readings"]

    cut = before.groupby(keys, as_index=False).agg(
        cut_total=("total", "sum"),
        cut_n=("n_readings", "sum"),
        cut_zero=("n_zero", "sum"),
        n_hours_to_cutoff=("hour", "nunique"),
        pm25_peak_hour=("hour_mean", "max"),
        hour_std_to_cutoff=("hour_mean", lambda s: s.std(ddof=0)),
    )
    cut["pm25_to_cutoff"] = cut["cut_total"] / cut["cut_n"]
    cut["zero_share_to_cutoff"] = cut["cut_zero"] / cut["cut_n"]
    late = last6.groupby(keys, as_index=False).agg(t=("total", "sum"), n=("n_readings", "sum"))
    late["pm25_last6h"] = late["t"] / late["n"]

    cut_columns = [
        "n_hours_to_cutoff", "pm25_to_cutoff", "pm25_peak_hour",
        "zero_share_to_cutoff", "hour_std_to_cutoff",
    ]
    out = full.merge(cut[[*keys, *cut_columns]], on=keys, how="left").merge(
        late[[*keys, "pm25_last6h"]], on=keys, how="left"
    )
    return out.drop(columns=["total", "n_zero"])


def _complete_daily(
    observed: pd.DataFrame, min_hours: int, decision_hour: int = config.DECISION_HOUR,
    min_cut_hours: int | None = None,
) -> pd.DataFrame:
    """Add empty rows for missing dates and blank values that fail coverage rules.

    Full-day mean: needs ``min_hours`` distinct hours. Cut-off values: need the same
    share of the hours before the cut-off (e.g. 18 of 24 → 14 of 18), or
    ``min_cut_hours`` when given (round 2 experiment C1; labels are unaffected).
    """
    columns = DAILY_OUTPUT_COLUMNS + QC_STAT_COLUMNS
    if observed.empty:
        return pd.DataFrame(columns=columns)
    observed = observed.copy()
    for column in columns:
        if column not in observed.columns:
            observed[column] = np.nan
    min_cut = int(np.ceil(min_hours * decision_hour / 24)) if min_cut_hours is None else min_cut_hours
    completed = []
    for site, site_rows in observed.groupby("site", sort=False):
        start = pd.Timestamp(site_rows["date"].min())
        end = pd.Timestamp(site_rows["date"].max())
        calendar = pd.DataFrame({"date": pd.date_range(start, end, freq="D").date})
        calendar["site"] = site
        daily = calendar.merge(site_rows, on=["site", "date"], how="left")
        for column in COUNT_COLUMNS:
            daily[column] = daily[column].fillna(0).astype(int)
        daily.loc[daily["n_hours"] < min_hours, "pm25_mean"] = np.nan
        daily.loc[daily["n_hours_to_cutoff"] < min_cut, CUTOFF_COLUMNS] = np.nan
        completed.append(daily)
    return pd.concat(completed, ignore_index=True)[columns]


# --- Sensor fault checks -------------------------------------------------------


def _append_flag(flags: pd.Series, mask: pd.Series, label: str) -> pd.Series:
    mask = mask.fillna(False).astype(bool)
    return flags.where(~mask, flags.where(flags == "", flags + ";") + label)


def flag_sensor_faults(
    daily: pd.DataFrame,
    max_zero_share: float = config.QC_MAX_ZERO_SHARE,
    min_hourly_std: float = config.QC_MIN_HOURLY_STD,
) -> pd.DataFrame:
    """Blank values from a sensor that is stuck, and say why in ``qc_flag``.

    * ``stuck_zero``: more than ``max_zero_share`` of the day's readings are exactly 0.
      Real Accra air is never 0 µg/m³ all day; this is a sensor failure mode.
    * ``flatline``: hourly means barely move (std below ``min_hourly_std``).

    Full-day and cut-off values are judged separately, each from its own hours, so
    a fault after the cut-off cannot remove a decision-time value (no leakage).
    """
    out = daily.copy()
    flags = pd.Series("", index=out.index, dtype=object)
    checks = [
        ("pm25_mean", ["pm25_mean"], "zero_share", "hour_std", ""),
        ("pm25_to_cutoff", CUTOFF_COLUMNS, "zero_share_to_cutoff", "hour_std_to_cutoff", "_cutoff"),
    ]
    for value, targets, zero, std, suffix in checks:
        if zero not in out.columns:
            continue
        has_value = out[value].notna()
        stuck = has_value & (out[zero] > max_zero_share)
        flat = has_value & ~stuck & (out[std] < min_hourly_std)
        flags = _append_flag(flags, stuck, f"stuck_zero{suffix}")
        flags = _append_flag(flags, flat, f"flatline{suffix}")
        out.loc[stuck | flat, targets] = np.nan
    out["qc_flag"] = flags
    return out.drop(columns=[c for c in QC_STAT_COLUMNS if c in out.columns])


def flag_cross_site_spikes(
    daily: pd.DataFrame,
    sites: pd.DataFrame,
    ratio: float = config.QC_SPIKE_RATIO,
    min_diff: float = config.QC_SPIKE_MIN_DIFF,
) -> pd.DataFrame:
    """Blank a sensor's value when it towers over every sensor at other positions.

    Accra's two positions are ~9 km apart and track each other closely (regional
    episodes such as Harmattan raise both). A sensor more than ``ratio`` times AND
    more than ``min_diff`` µg/m³ above the median of the other positions that day is
    treated as faulty (``spike`` / ``spike_cutoff`` in ``qc_flag``). Days with no
    reading elsewhere are left alone. Full-day and cut-off values are checked
    against their own kind, so the cut-off check uses only pre-cut-off readings.
    """
    out = daily.copy()
    if "qc_flag" not in out.columns:
        out["qc_flag"] = ""
    position = sites.set_index(sites["site"].astype(str))["colocation_group"]
    out["_position"] = out["site"].astype(str).map(position)
    if out["_position"].nunique(dropna=True) < 2:
        return out.drop(columns="_position")
    for value, targets, label in [
        ("pm25_mean", ["pm25_mean"], "spike"),
        ("pm25_to_cutoff", CUTOFF_COLUMNS, "spike_cutoff"),
    ]:
        per_position = out.groupby(["date", "_position"])[value].median().unstack()
        reference = pd.Series(np.nan, index=out.index)
        for name in per_position.columns:
            others = per_position.drop(columns=name).median(axis=1)
            rows = out["_position"] == name
            reference[rows] = out.loc[rows, "date"].map(others).to_numpy()
        spike = (out[value] > ratio * reference) & (out[value] - reference > min_diff)
        out["qc_flag"] = _append_flag(out["qc_flag"], spike, label)
        out.loc[spike.fillna(False), targets] = np.nan
    return out.drop(columns="_position")


def daily_aggregate(
    readings: pd.DataFrame,
    min_hours: int = config.DAILY_MIN_HOURS,
    decision_hour: int = config.DECISION_HOUR,
    min_cut_hours: int | None = None,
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
        return pd.DataFrame(columns=DAILY_OUTPUT_COLUMNS)
    hourly = (
        readings.assign(is_zero=readings["pm25"] == 0)
        .groupby(["site", "date", "hour"], as_index=False)
        .agg(total=("pm25", "sum"), n_readings=("pm25", "count"), n_zero=("is_zero", "sum"))
    )
    daily = _complete_daily(_summarise_hours(hourly, decision_hour), min_hours, decision_hour,
                            min_cut_hours)
    return flag_sensor_faults(daily)


# --- Sites and co-located sensors ----------------------------------------------


def site_metadata(readings: pd.DataFrame) -> pd.DataFrame:
    """Return one row per site with its location id, coordinates and co-location group.

    Sites whose coordinates match after rounding to ``COLOCATION_DECIMALS`` share a
    ``colocation_group`` named after that position, e.g. "5.651_-0.186". The name
    depends only on where the sensors are, so it stays the same whichever months are
    downloaded (sensor membership changes over the years). If a site reports more
    than one position, the most common one is used.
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
    sites["colocation_group"] = [
        position_name(lat, lon) for lat, lon in zip(sites["lat"], sites["lon"])
    ]
    return sites[columns].sort_values("site").reset_index(drop=True)


def position_name(lat: float, lon: float) -> str:
    """Stable site name for a position, e.g. ``position_name(5.6511, -0.186)`` → "5.651_-0.186"."""
    d = COLOCATION_DECIMALS
    return f"{round(float(lat), d):.{d}f}_{round(float(lon), d):.{d}f}"


def _drop_disagreeing(values: pd.Series, max_abs: float, max_rel: float) -> pd.Series:
    """Blank sensor values far from their group's median (needs 3+ sensors to judge)."""
    if values.notna().sum() < 3:
        return values
    median = values.median()
    limit = max(max_abs, max_rel * median)
    return values.where((values - median).abs() <= limit)


def merge_colocated(
    daily: pd.DataFrame,
    sites: pd.DataFrame,
    max_abs_dev: float = config.COLOCATED_MAX_ABS_DEV,
    max_rel_dev: float = config.COLOCATED_MAX_REL_DEV,
) -> pd.DataFrame:
    """Average co-located sensors into one row per co-location group and day.

    Quality check first: when 3 or more sensors in a group report a value, any sensor
    further than ``max(max_abs_dev, max_rel_dev × median)`` from the group median is
    treated as faulty for that value and day. Each value column is checked on its own,
    so the decision-time columns never depend on readings after the cut-off.

    Value columns become the mean of the remaining sensors (empty only when none is
    valid). ``n_readings`` is summed; hour counts take the best sensor; ``n_sensors``
    counts sensors with a valid full-day mean after the check. ``site`` becomes the
    group (position) name.
    """
    groups = sites.set_index(sites["site"].astype(str))["colocation_group"]
    unknown = set(daily["site"].astype(str)).difference(groups.index)
    if unknown:
        raise ValueError(f"sites has no row for: {sorted(unknown)}")
    merged = daily.assign(site=daily["site"].astype(str).map(groups)).copy()
    values = [c for c in VALUE_COLUMNS if c in merged.columns]
    for column in values:
        merged[column] = merged.groupby(["site", "date"])[column].transform(
            _drop_disagreeing, max_abs=max_abs_dev, max_rel=max_rel_dev
        )
    aggregations = {column: (column, "mean") for column in values}
    aggregations["n_readings"] = ("n_readings", "sum")
    for column in ("n_hours", "n_hours_to_cutoff"):
        if column in merged.columns:
            aggregations[column] = (column, "max")
    aggregations["n_sensors"] = ("pm25_mean", "count")
    if "qc_flag" in merged.columns:
        merged["_flagged"] = merged["qc_flag"].fillna("") != ""
        aggregations["n_flagged"] = ("_flagged", "sum")
    out = merged.groupby(["site", "date"], as_index=False).agg(**aggregations)
    extra = ["n_sensors"] + (["n_flagged"] if "n_flagged" in out.columns else [])
    ordered = [c for c in DAILY_OUTPUT_COLUMNS if c in out.columns] + extra
    return out[ordered].sort_values(["site", "date"]).reset_index(drop=True)


# --- Build the shared file -----------------------------------------------------


def build_daily_file(
    raw_paths: Iterable[str | Path],
    output_path: str | Path | None = None,
    min_hours: int = config.DAILY_MIN_HOURS,
    merge_sites: bool = config.MERGE_COLOCATED_SENSORS,
    sites_path: str | Path | None = None,
    decision_hour: int = config.DECISION_HOUR,
    min_cut_hours: int | None = None,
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
                readings.assign(is_zero=readings["pm25"] == 0)
                .groupby(["site", "date", "hour"], as_index=False)
                .agg(
                    total=("pm25", "sum"),
                    n_readings=("pm25", "count"),
                    n_zero=("is_zero", "sum"),
                )
            )
    if hourly_parts:
        hourly = (
            pd.concat(hourly_parts, ignore_index=True)
            .groupby(["site", "date", "hour"], as_index=False)
            .agg(total=("total", "sum"), n_readings=("n_readings", "sum"), n_zero=("n_zero", "sum"))
        )
        daily = _complete_daily(_summarise_hours(hourly, decision_hour), min_hours, decision_hour,
                                min_cut_hours)
    else:
        daily = _complete_daily(pd.DataFrame(), min_hours, decision_hour, min_cut_hours)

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
    daily = flag_sensor_faults(daily)
    if not daily.empty:
        daily = flag_cross_site_spikes(daily, sites)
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
