"""Model inputs for each site-day, using only what is known at decision time.

The warning for day D+1 is issued at ``config.DECISION_HOUR`` (proposed 18:00) on
day D. So for day D a feature may use:

* full-day values from D-1 and earlier (those days are over);
* day D's values from hours before the cut-off (``pm25_to_cutoff`` and friends,
  CAMS and weather in ``exogenous_daily.csv``);
* the calendar.

It never uses day D's full-day mean (it includes the evening and night, after the
decision) or anything dated after D. ``tests/test_features.py`` checks both.

Lags and windows are taken on a complete daily calendar per site, so "yesterday"
is always the previous calendar day, never just the previous row.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from src import config

PM_FEATURES = [
    "pm25_today",          # mean so far today (before the cut-off)
    "pm25_last6h",         # mean of the 6 hours before the cut-off
    "pm25_peak_hour",      # highest hourly mean so far today
    "pm25_yesterday",      # full-day mean of D-1
    "pm25_change_1d",      # today so far minus yesterday
    "pm25_mean_3d",        # mean of today so far, D-1, D-2
    "pm25_mean_7d",        # mean of today so far, D-1 .. D-6
    "days_above_7d",       # how many of D-1 .. D-7 were above the threshold
]
CALENDAR_FEATURES = ["day_of_week", "month_sin", "month_cos", "harmattan_month"]
EXOGENOUS_FEATURES = [
    "cams_pm25",
    "cams_dust",
    "cams_aod",
    "rh_pct",
    "temp_c",
    "dewpoint_c",
    "precip_mm",
    "wind_u_kmh",
    "wind_v_kmh",
    "rh_change_1d",        # humidity today vs yesterday (falling = drying, Harmattan onset)
    "dust_change_1d",      # CAMS dust today vs yesterday (rising = dust arriving)
]
FEATURE_COLUMNS = PM_FEATURES + CALENDAR_FEATURES + EXOGENOUS_FEATURES
"""Every column ``make_features`` returns besides ``site`` and ``date``, in order."""

_EXOGENOUS_INPUTS = EXOGENOUS_FEATURES[:-2]


def _on_calendar(rows: pd.DataFrame) -> pd.DataFrame:
    """Reindex one site's rows to every calendar day between its first and last date."""
    rows = rows.set_index("date").sort_index()
    full = pd.date_range(rows.index.min(), rows.index.max(), freq="D")
    return rows.reindex(full).rename_axis("date")


def _pm_features(site_rows: pd.DataFrame, threshold: float) -> pd.DataFrame:
    cal = _on_calendar(site_rows)
    full_day = cal["pm25_mean"]
    # Decision-time "today": readings before the cut-off. If the caller only has the
    # full-day mean (e.g. the app after midnight), use it; see module docstring.
    today = cal["pm25_to_cutoff"] if "pm25_to_cutoff" in cal else full_day
    past = full_day.shift(1)  # complete calendar, so shift(1) is exactly D-1

    out = pd.DataFrame(index=cal.index)
    out["pm25_today"] = today
    out["pm25_last6h"] = cal["pm25_last6h"] if "pm25_last6h" in cal else np.nan
    out["pm25_peak_hour"] = cal["pm25_peak_hour"] if "pm25_peak_hour" in cal else np.nan
    out["pm25_yesterday"] = past
    out["pm25_change_1d"] = today - past
    for days, min_periods, name in [(3, 2, "pm25_mean_3d"), (7, 4, "pm25_mean_7d")]:
        window = pd.concat(
            [today.rename(0)] + [full_day.shift(k).rename(k) for k in range(1, days)], axis=1
        )
        out[name] = window.mean(axis=1).where(window.notna().sum(axis=1) >= min_periods)
    above = pd.concat([full_day.shift(k) for k in range(1, 8)], axis=1)
    out["days_above_7d"] = (above > threshold).sum(axis=1).where(above.notna().any(axis=1))
    return out


def _exogenous_features(dates: pd.DatetimeIndex, weather: pd.DataFrame | None) -> pd.DataFrame:
    out = pd.DataFrame(index=dates)
    if weather is None or weather.empty:
        for column in EXOGENOUS_FEATURES:
            out[column] = np.nan
        return out
    w = weather.set_index("date").sort_index()
    w = w[~w.index.duplicated(keep="last")]
    full = pd.date_range(min(dates.min(), w.index.min()), max(dates.max(), w.index.max()), freq="D")
    w = w.reindex(full)
    for column in _EXOGENOUS_INPUTS:
        w[column] = w[column] if column in w else np.nan
    w["rh_change_1d"] = w["rh_pct"] - w["rh_pct"].shift(1)
    w["dust_change_1d"] = w["cams_dust"] - w["cams_dust"].shift(1)
    return w.reindex(dates)[EXOGENOUS_FEATURES]


def make_features(
    daily: pd.DataFrame,
    weather: pd.DataFrame | None = None,
    threshold: float = config.PM25_THRESHOLD,
) -> pd.DataFrame:
    """Return one row per input site-day: ``site``, ``date`` and ``FEATURE_COLUMNS``.

    ``daily`` needs ``site, date, pm25_mean``; the decision-time columns from
    ``src.data`` (``pm25_to_cutoff``, ``pm25_last6h``, ``pm25_peak_hour``) are used
    when present. ``weather`` is ``exogenous_daily.csv`` (joined on site and date)
    or any table with a ``date`` column and some of the driver columns (joined on
    date); ``None`` leaves the driver features empty for the model's imputer.
    Each row only uses data dated on or before its own date.
    """
    missing = {"site", "date", "pm25_mean"}.difference(daily.columns)
    if missing:
        raise ValueError(f"daily is missing columns: {sorted(missing)}")
    frame = daily.copy()
    frame["site"] = frame["site"].astype(str)
    frame["date"] = pd.to_datetime(frame["date"])
    if frame.duplicated(["site", "date"]).any():
        raise ValueError("daily has more than one row for some site and date")
    if weather is not None:
        weather = weather.copy()
        weather["date"] = pd.to_datetime(weather["date"])
        if "site" in weather:
            weather["site"] = weather["site"].astype(str)

    parts = []
    for site, rows in frame.groupby("site", sort=True):
        pm = _pm_features(rows, threshold)
        site_weather = weather
        if weather is not None and "site" in weather:
            site_weather = weather.loc[weather["site"] == site].drop(columns="site")
        exo = _exogenous_features(pm.index, site_weather)
        features = pm.join(exo)
        features = features.loc[features.index.isin(rows["date"])]
        features.insert(0, "site", site)
        parts.append(features.reset_index())

    out = pd.concat(parts, ignore_index=True)
    month = out["date"].dt.month
    out["day_of_week"] = out["date"].dt.day_of_week
    out["month_sin"] = np.sin(2 * np.pi * month / 12)
    out["month_cos"] = np.cos(2 * np.pi * month / 12)
    out["harmattan_month"] = month.isin(config.HARMATTAN_MONTHS).astype(int)
    return out[["site", "date", *FEATURE_COLUMNS]].sort_values(["site", "date"]).reset_index(
        drop=True
    )
