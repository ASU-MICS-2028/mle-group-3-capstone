import pandas as pd
import pytest

from src.sensor_check import monthly_site_ratio, sensor_vs_cams


def test_ratio_and_periods_per_site_and_season():
    dates = pd.to_datetime(["2023-12-01", "2023-12-02", "2023-12-03", "2024-06-01", "2025-12-01"])
    daily = pd.DataFrame({"site": "a", "date": dates, "pm25_mean": [30, 60, 50, 20, 30]})
    cams = pd.DataFrame({"site": "a", "date": dates, "cams_pm25": [15, 30, 25, 10, None]})
    t = sensor_vs_cams(daily, cams).set_index(["season", "period"])
    row = t.loc[("2023/24", "Harmattan")]
    assert row["days"] == 3
    assert row["ratio_of_means"] == pytest.approx(2.0)
    assert row["share_above_threshold"] == pytest.approx(2 / 3)
    assert t.loc[("2023/24", "other months"), "days"] == 1
    assert ("2025/26", "Harmattan") not in t.index  # CAMS missing that day


def test_sep_nov_uses_only_the_start_of_each_season():
    dates = pd.to_datetime(["2025-10-01", "2026-10-01"])  # both in season 2025/26
    daily = pd.DataFrame({"site": "a", "date": dates, "pm25_mean": [20, 40]})
    cams = pd.DataFrame({"site": "a", "date": dates, "cams_pm25": [10, 10]})
    t = sensor_vs_cams(daily, cams).set_index(["season", "period"])
    row = t.loc[("2025/26", "Sep-Nov (season start)")]
    assert row["days"] == 1
    assert row["sensor_mean"] == pytest.approx(20)


def test_monthly_site_ratio_drops_months_missing_a_site():
    daily = pd.DataFrame({
        "site": ["a", "a", "b", "b", "a"],
        "date": ["2024-01-01", "2024-01-02", "2024-01-05", "2024-01-06", "2024-02-01"],
        "pm25_mean": [30, 50, 20, 20, 10],
    })
    t = monthly_site_ratio(daily, "a", "b")
    assert list(t["month"]) == ["2024-01"]
    assert t["ratio"].iloc[0] == pytest.approx(2.0)
