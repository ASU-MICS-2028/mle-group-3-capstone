"""Compare each site's sensor PM2.5 with the CAMS model, by season (datasheet E1).

CAMS is an independent, modelled estimate at the same position, so it cannot tell
which is "right", but a change in the sensor-to-CAMS ratio between seasons at one
site and not the other points to a change in the sensor rather than in the air.
"""

from __future__ import annotations

import pandas as pd

from src import config

SEASON_EDGES = ("2023-09-01", "2024-09-01", "2025-09-01", "2026-11-01")
SEASON_LABELS = ("2023/24", "2024/25", "2025/26")


def sensor_vs_cams(daily: pd.DataFrame, exogenous: pd.DataFrame) -> pd.DataFrame:
    """One row per site x season x period (Harmattan / other months / Sep-Nov).

    ``daily`` needs ``site``, ``date``, ``pm25_mean``; ``exogenous`` needs ``site``, ``date``,
    ``cams_pm25``. Only days with both values count.
    """
    frame = daily[["site", "date", "pm25_mean"]].merge(
        exogenous[["site", "date", "cams_pm25"]], on=["site", "date"], how="inner"
    ).dropna(subset=["pm25_mean", "cams_pm25"])
    frame["date"] = pd.to_datetime(frame["date"])
    frame["season"] = pd.cut(frame["date"], pd.to_datetime(list(SEASON_EDGES)),
                             labels=list(SEASON_LABELS), right=False)
    month = frame["date"].dt.month
    periods = {
        "Harmattan": month.isin(config.HARMATTAN_MONTHS),
        "other months": ~month.isin(config.HARMATTAN_MONTHS),
        "Sep-Nov": month.isin((9, 10, 11)),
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
