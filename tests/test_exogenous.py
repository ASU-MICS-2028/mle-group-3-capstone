"""Tests for decision-time aggregation of outside drivers (CAMS and weather)."""

import math

import pandas as pd
import pytest

from src.exogenous import aggregate_to_cutoff, build_exogenous_table


def _hours(day, n=24, **overrides):
    frame = pd.DataFrame(
        {
            "time": pd.date_range(f"{day}T00:00", periods=n, freq="h"),
            "cams_pm25": 10.0,
            "cams_dust": 5.0,
            "cams_aod": 0.3,
            "rh_pct": 80.0,
            "temp_c": 27.0,
            "dewpoint_c": 23.0,
            "precip_mm": 0.0,
            "wind_speed_kmh": 10.0,
            "wind_direction_deg": 45.0,
        }
    )
    for column, value in overrides.items():
        frame[column] = value
    return frame


def test_hours_at_or_after_the_cutoff_do_not_change_day_d_values():
    hourly = _hours("2024-01-10")
    changed = hourly.copy()
    late = changed["time"].dt.hour >= 18
    changed.loc[late, ["cams_pm25", "cams_dust", "rh_pct", "precip_mm"]] = [999, 999, 1, 50]

    base = aggregate_to_cutoff(hourly, decision_hour=18)
    after = aggregate_to_cutoff(changed, decision_hour=18)

    pd.testing.assert_frame_equal(base, after)
    assert base.loc[0, "n_hours_exog"] == 18


def test_north_easterly_wind_points_south_west():
    daily = aggregate_to_cutoff(_hours("2024-01-10"), decision_hour=18)
    u, v = daily.loc[0, "wind_u_kmh"], daily.loc[0, "wind_v_kmh"]
    assert u == pytest.approx(-10 * math.sin(math.radians(45)))
    assert v == pytest.approx(-10 * math.cos(math.radians(45)))


def test_rain_is_summed_and_empty_rain_stays_empty():
    hourly = _hours("2024-01-10", precip_mm=0.5)
    assert aggregate_to_cutoff(hourly, 18).loc[0, "precip_mm"] == pytest.approx(9.0)
    hourly["precip_mm"] = float("nan")
    assert pd.isna(aggregate_to_cutoff(hourly, 18).loc[0, "precip_mm"])


def test_table_has_rows_for_sensor_ids_and_their_group(monkeypatch):
    sites = pd.DataFrame(
        {
            "site": ["1", "2", "3"],
            "lat": [5.651, 5.651, 5.568],
            "lon": [-0.186, -0.186, -0.206],
            "colocation_group": ["1+2", "1+2", "3"],
        }
    )
    calls = []

    def fake_fetch(lat, lon, start, end, session):
        calls.append((lat, lon))
        return _hours("2024-01-10")

    monkeypatch.setattr("src.exogenous.fetch_hourly_drivers", fake_fetch)
    table = build_exogenous_table(sites, "2024-01-10", "2024-01-10", session=object())

    assert len(calls) == 2  # one fetch per distinct position
    assert sorted(table["site"]) == ["1", "1+2", "2", "3"]
