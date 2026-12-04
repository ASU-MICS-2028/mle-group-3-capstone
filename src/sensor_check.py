"""Compare each site's sensor PM2.5 with the CAMS model, by season (datasheet E1).

CAMS is an independent, modelled estimate at the same position, so it cannot tell
which is "right", but a change in the sensor-to-CAMS ratio between seasons at one
site and not the other points to a change in the sensor rather than in the air.
"""

from __future__ import annotations

import pandas as pd

from src import config


def sensor_vs_cams(daily: pd.DataFrame, exogenous: pd.DataFrame) -> pd.DataFrame:
    """One row per site x season x period.

    Periods: "Harmattan" (``config.HARMATTAN_MONTHS``), "other months", and
    "Sep-Nov (season start)": September to November of the season's first year only,
    so 2025/26 holds Sep-Nov 2025 and not Sep-Oct 2026.

    The sensor value is the full-day mean; the CAMS value is the mean of the hours
    before ``config.DECISION_HOUR`` (``src/exogenous.py``).

    ``daily`` needs ``site``, ``date``, ``pm25_mean``; ``exogenous`` needs ``site``, ``date``,
    ``cams_pm25``. Only days with both values count.
    """
    frame = daily[["site", "date", "pm25_mean"]].merge(
        exogenous[["site", "date", "cams_pm25"]], on=["site", "date"], how="inner"
    ).dropna(subset=["pm25_mean", "cams_pm25"])
    frame["date"] = pd.to_datetime(frame["date"])
    frame["season"] = pd.cut(frame["date"], pd.to_datetime(list(config.SEASON_EDGES)),
                             labels=list(config.SEASON_LABELS), right=False)
    month = frame["date"].dt.month
    season_start_year = frame["season"].astype(str).str[:4].astype(int)
    periods = {
        "Harmattan": month.isin(config.HARMATTAN_MONTHS),
        "other months": ~month.isin(config.HARMATTAN_MONTHS),
        "Sep-Nov (season start)": month.isin((9, 10, 11))
        & (frame["date"].dt.year == season_start_year),
    }
    records = []
    for period, mask in periods.items():
        for (site, season), g in frame.loc[mask].groupby(["site", "season"], observed=True):
            records.append({
                "site": site, "season": season, "period": period, "days": len(g),
                "sensor_mean": g["pm25_mean"].mean(), "cams_mean": g["cams_pm25"].mean(),
                "ratio_of_means": g["pm25_mean"].mean() / g["cams_pm25"].mean(),
                "correlation": g["pm25_mean"].corr(g["cams_pm25"]) if len(g) > 2 else float("nan"),
                "share_above_threshold": (g["pm25_mean"] > config.PM25_THRESHOLD).mean(),
            })
    return pd.DataFrame(records)


def monthly_site_ratio(daily: pd.DataFrame, site_a: str, site_b: str) -> pd.DataFrame:
    """Mean sensor PM2.5 per month at two sites and the ratio a / b.

    Months where either site has no reading are dropped. Shows when two sites that
    should see similar air start to read apart.
    """
    frame = daily.loc[daily["site"].isin([site_a, site_b]), ["site", "date", "pm25_mean"]].copy()
    frame["month"] = pd.to_datetime(frame["date"]).dt.to_period("M").astype(str)
    means = frame.groupby(["month", "site"])["pm25_mean"].mean().unstack().dropna()
    return pd.DataFrame({
        "month": means.index, f"mean_{site_a}": means[site_a].values,
        f"mean_{site_b}": means[site_b].values,
        "ratio": (means[site_a] / means[site_b]).values,
    })
