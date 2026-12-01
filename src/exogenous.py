"""Outside drivers of PM2.5 for each site and day, known by the decision time.

Two free Open-Meteo sources, fetched hourly at each sensor location:

* CAMS global atmospheric composition (air-quality API): modelled PM2.5, desert
  dust and aerosol optical depth. Harmattan dust comes from the Sahara, which our
  sensors cannot see coming; CAMS can.
* ERA5 reanalysis weather (archive API): humidity, temperature, dew point, wind
  and rain. Dry north-easterly wind and falling humidity mark Harmattan days.

Leakage rule: for day D we only average hours that start before
``config.DECISION_HOUR`` on day D. Archived values for day D+1 are never used,
because the archive is built after the fact (it is not the forecast a user would
have seen on day D).
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import requests

from src import config

CAMS_VARIABLES = {"pm2_5": "cams_pm25", "dust": "cams_dust", "aerosol_optical_depth": "cams_aod"}
WEATHER_VARIABLES = {
    "relative_humidity_2m": "rh_pct",
    "temperature_2m": "temp_c",
    "dew_point_2m": "dewpoint_c",
    "precipitation": "precip_mm",
    "wind_speed_10m": "wind_speed_kmh",
    "wind_direction_10m": "wind_direction_deg",
}
EXOGENOUS_COLUMNS = [
    "cams_pm25",
    "cams_dust",
    "cams_aod",
    "rh_pct",
    "temp_c",
    "dewpoint_c",
    "precip_mm",
    "wind_speed_kmh",
    "wind_u_kmh",
    "wind_v_kmh",
]


def _fetch_hourly(
    url: str,
    variables: dict[str, str],
    latitude: float,
    longitude: float,
    start: date,
    end: date,
    session: requests.Session,
) -> pd.DataFrame:
    response = session.get(
        url,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "hourly": ",".join(variables),
            "timezone": config.TIMEZONE,
        },
        timeout=(10, 120),
    )
    response.raise_for_status()
    hourly = response.json().get("hourly")
    if not isinstance(hourly, dict) or "time" not in hourly:
        raise ValueError(f"{url} returned no hourly data")
    missing = set(variables).difference(hourly)
    if missing:
        raise ValueError(f"{url} is missing variables: {sorted(missing)}")
    frame = pd.DataFrame(hourly).rename(columns={"time": "time", **variables})
    frame["time"] = pd.to_datetime(frame["time"])
    return frame


def fetch_hourly_drivers(
    latitude: float,
    longitude: float,
    start_date: str | date,
    end_date: str | date,
    *,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    """Return one row per local hour with CAMS composition and ERA5 weather columns."""
    start, end = pd.Timestamp(start_date).date(), pd.Timestamp(end_date).date()
    if start > end:
        raise ValueError("start_date must not be after end_date")
    client = session or requests.Session()
    cams = _fetch_hourly(
        config.OPEN_METEO_AIR_QUALITY_URL, CAMS_VARIABLES, latitude, longitude, start, end, client
    )
    weather = _fetch_hourly(
        config.OPEN_METEO_ARCHIVE_URL, WEATHER_VARIABLES, latitude, longitude, start, end, client
    )
    return cams.merge(weather, on="time", how="outer").sort_values("time").reset_index(drop=True)


def aggregate_to_cutoff(
    hourly: pd.DataFrame, decision_hour: int = config.DECISION_HOUR
) -> pd.DataFrame:
    """Average hourly drivers over the hours of each day that start before the cut-off.

    Rain is summed. Wind is averaged as a vector: direction is where the wind comes
    FROM (meteorological convention), so a north-easterly Harmattan wind gives
    negative ``wind_u_kmh`` (blowing west) and negative ``wind_v_kmh`` (blowing south).
    """
    frame = hourly.copy()
    frame["time"] = pd.to_datetime(frame["time"])
    frame = frame.loc[frame["time"].dt.hour < decision_hour].copy()
    radians = np.deg2rad(frame["wind_direction_deg"])
    frame["wind_u_kmh"] = -frame["wind_speed_kmh"] * np.sin(radians)
    frame["wind_v_kmh"] = -frame["wind_speed_kmh"] * np.cos(radians)
    frame["date"] = frame["time"].dt.date
    means = [c for c in EXOGENOUS_COLUMNS if c != "precip_mm"]
    daily = frame.groupby("date").agg(
        **{c: (c, "mean") for c in means},
        precip_mm=("precip_mm", lambda s: s.sum(min_count=1)),
        n_hours_exog=("time", "nunique"),
    )
    return daily.reset_index()[["date", *EXOGENOUS_COLUMNS, "n_hours_exog"]]


def build_exogenous_table(
    sites: pd.DataFrame,
    start_date: str | date,
    end_date: str | date,
    *,
    session: requests.Session | None = None,
    decision_hour: int = config.DECISION_HOUR,
) -> pd.DataFrame:
    """Return drivers per site and day, keyed so both daily-table modes can join.

    One fetch per distinct position. Rows are written for each sensor id and for each
    co-location group, so the table joins on ``site, date`` whether or not
    co-located sensors were merged.
    """
    client = session or requests.Session()
    positions = sites.drop_duplicates("colocation_group")
    frames = []
    for _, position in positions.iterrows():
        hourly = fetch_hourly_drivers(
            position["lat"], position["lon"], start_date, end_date, session=client
        )
        daily = aggregate_to_cutoff(hourly, decision_hour)
        group = position["colocation_group"]
        members = sites.loc[sites["colocation_group"] == group, "site"].astype(str)
        for name in sorted({group, *members}):
            frames.append(daily.assign(site=name))
    if not frames:
        return pd.DataFrame(columns=["site", "date", *EXOGENOUS_COLUMNS, "n_hours_exog"])
    out = pd.concat(frames, ignore_index=True)
    return out[["site", "date", *EXOGENOUS_COLUMNS, "n_hours_exog"]]
