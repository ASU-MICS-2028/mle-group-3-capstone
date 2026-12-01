"""Tests for decision-time features (M3): correct values and no future information."""

import numpy as np
import pandas as pd
import pytest

from src.features import FEATURE_COLUMNS, make_features


def _daily(n=12, site="a", start="2024-01-01"):
    dates = pd.date_range(start, periods=n, freq="D")
    full = np.arange(10.0, 10.0 + 5 * n, 5.0)[:n]
    return pd.DataFrame(
        {
            "site": site,
            "date": dates,
            "pm25_mean": full,
            "pm25_to_cutoff": full - 1,
            "pm25_last6h": full - 2,
            "pm25_peak_hour": full + 10,
        }
    )


def _weather(dates, site=None):
    w = pd.DataFrame(
        {
            "date": dates,
            "cams_pm25": np.linspace(10, 30, len(dates)),
            "cams_dust": np.linspace(5, 60, len(dates)),
            "cams_aod": 0.4,
            "rh_pct": np.linspace(85, 50, len(dates)),
            "temp_c": 27.0,
            "dewpoint_c": 22.0,
            "precip_mm": 0.0,
            "wind_u_kmh": -5.0,
            "wind_v_kmh": -3.0,
        }
    )
    if site is not None:
        w.insert(0, "site", site)
    return w


def test_values_for_one_day():
    daily = _daily()
    feats = make_features(daily, _weather(daily["date"], site="a"))
    row = feats.loc[feats["date"] == "2024-01-08"].iloc[0]  # day index 7, full = 45
    assert row["pm25_today"] == 44  # to-cutoff, not the full-day 45
    assert row["pm25_yesterday"] == 40
    assert row["pm25_change_1d"] == 4
    assert row["pm25_mean_3d"] == pytest.approx((44 + 40 + 35) / 3)
    assert row["pm25_mean_7d"] == pytest.approx((44 + 40 + 35 + 30 + 25 + 20 + 15) / 7)
    assert row["days_above_7d"] == 1  # D-1..D-7 = 40, 35, 30, 25, 20, 15, 10 -> only 40 > 35
    assert row["harmattan_month"] == 1
    assert row["rh_change_1d"] < 0 and row["dust_change_1d"] > 0
    assert list(feats.columns) == ["site", "date", *FEATURE_COLUMNS]


def test_changing_the_future_does_not_change_today():
    daily = _daily()
    weather = _weather(daily["date"], site="a")
    base = make_features(daily, weather)

    day = pd.Timestamp("2024-01-08")
    future_daily = daily.copy()
    later = future_daily["date"] > day
    future_daily.loc[later, ["pm25_mean", "pm25_to_cutoff", "pm25_last6h", "pm25_peak_hour"]] = 999
    future_weather = weather.copy()
    future_weather.loc[future_weather["date"] > day, ["cams_dust", "rh_pct"]] = [999, 1]
    changed = make_features(future_daily, future_weather)

    pick = lambda f: f.loc[f["date"] <= day, FEATURE_COLUMNS].reset_index(drop=True)
    pd.testing.assert_frame_equal(pick(base), pick(changed))


def test_todays_full_day_mean_is_not_used_when_cutoff_values_exist():
    daily = _daily()
    changed = daily.copy()
    day = pd.Timestamp("2024-01-08")
    changed.loc[changed["date"] == day, "pm25_mean"] = 500  # known only after 18:00
    a = make_features(daily).set_index("date").loc[day, FEATURE_COLUMNS]
    b = make_features(changed).set_index("date").loc[day, FEATURE_COLUMNS]
    pd.testing.assert_series_equal(a, b)


def test_yesterday_means_the_previous_calendar_day_not_the_previous_row():
    daily = _daily().drop(index=6)  # 2024-01-07 missing
    row = make_features(daily).set_index("date").loc[pd.Timestamp("2024-01-08")]
    assert np.isnan(row["pm25_yesterday"])
    assert np.isnan(row["pm25_change_1d"])


def test_sites_do_not_mix_and_rows_match_input():
    a, b = _daily(site="a"), _daily(site="b").assign(pm25_mean=100.0, pm25_to_cutoff=100.0)
    feats = make_features(pd.concat([a, b], ignore_index=True))
    assert len(feats) == len(a) + len(b)
    row = feats.loc[(feats["site"] == "a") & (feats["date"] == "2024-01-08")].iloc[0]
    assert row["pm25_yesterday"] == 40


def test_app_contract_minimal_input_and_no_weather():
    """Eric's predict.py passes only site, date, pm25_mean and maybe no weather."""
    daily = _daily()[["site", "date", "pm25_mean"]]
    feats = make_features(daily, None)
    row = feats.set_index("date").loc[pd.Timestamp("2024-01-08")]
    assert row["pm25_today"] == 45  # falls back to the full-day mean
    assert np.isnan(row["cams_dust"])
    assert list(feats.columns) == ["site", "date", *FEATURE_COLUMNS]


def test_date_only_weather_is_joined_on_date():
    daily = _daily()
    feats = make_features(daily, _weather(daily["date"]))
    assert feats["cams_pm25"].notna().all()
