"""Fetch daily Accra weather from the Open-Meteo historical archive."""

from __future__ import annotations

from datetime import date

import pandas as pd
import requests

from src import config

DAILY_VARIABLES = [
    "temperature_2m_mean",
    "relative_humidity_2m_mean",
    "precipitation_sum",
    "wind_speed_10m_mean",
    "wind_direction_10m_dominant",
]


def fetch_daily_weather(
    start_date: str | date,
    end_date: str | date,
    *,
    session: requests.Session | None = None,
) -> pd.DataFrame:
    """Return one historical weather row per Accra local date in the range."""
    start = pd.Timestamp(start_date).date()
    end = pd.Timestamp(end_date).date()
    if start > end:
        raise ValueError("start_date must not be after end_date")

    client = session or requests.Session()
    response = client.get(
        config.OPEN_METEO_ARCHIVE_URL,
        params={
            "latitude": config.ACCRA_LATITUDE,
            "longitude": config.ACCRA_LONGITUDE,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "daily": ",".join(DAILY_VARIABLES),
            "timezone": config.TIMEZONE,
        },
        timeout=(10, 60),
    )
    response.raise_for_status()
    payload = response.json()
    daily = payload.get("daily")
    if not isinstance(daily, dict) or "time" not in daily:
        raise ValueError("Open-Meteo response does not contain daily dates")

    frame = pd.DataFrame(daily).rename(
        columns={
            "temperature_2m_mean": "temperature_mean_c",
            "relative_humidity_2m_mean": "relative_humidity_mean_pct",
            "precipitation_sum": "precipitation_mm",
            "wind_speed_10m_mean": "wind_speed_mean_kmh",
            "wind_direction_10m_dominant": "wind_direction_dominant_deg",
            "time": "date",
        }
    )
    expected = {
        "date",
        "temperature_mean_c",
        "relative_humidity_mean_pct",
        "precipitation_mm",
        "wind_speed_mean_kmh",
        "wind_direction_dominant_deg",
    }
    missing = expected.difference(frame.columns)
    if missing:
        raise ValueError(f"Open-Meteo response is missing variables: {sorted(missing)}")
    frame["date"] = pd.to_datetime(frame["date"]).dt.date
    frame = frame[
        [
            "date",
            "temperature_mean_c",
            "relative_humidity_mean_pct",
            "precipitation_mm",
            "wind_speed_mean_kmh",
            "wind_direction_dominant_deg",
        ]
    ]
    if frame["date"].duplicated().any() or len(frame) != (end - start).days + 1:
        raise ValueError("Open-Meteo returned an incomplete or duplicate daily date series")
    return frame
