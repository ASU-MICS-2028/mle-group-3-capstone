import pandas as pd
import pytest

from src.sensor_check import sensor_vs_cams


def test_ratio_and_periods_per_site_and_season():
    dates = pd.to_datetime(["2023-12-01", "2023-12-02", "2023-12-03", "2024-06-01", "2025-12-01"])
    daily = pd.DataFrame({"site": "a", "date": dates, "pm25_mean": [30, 60, 50, 20, 30],
                          "pm25_to_cutoff": [15, 30, 30, 20, 30]})
    cams = pd.DataFrame({"site": "a", "date": dates, "cams_pm25": [15, 30, 25, 10, None]})
    t = sensor_vs_cams(daily, cams).set_index(["season", "period"])
    row = t.loc[("2023/24", "Harmattan")]
    assert row["days"] == 3
    assert row["ratio_of_means"] == pytest.approx(2.0)
    assert row["ratio_same_hours"] == pytest.approx(75 / 70)
    assert row["share_above_threshold"] == pytest.approx(2 / 3)
    assert t.loc[("2023/24", "other months"), "days"] == 1
    assert ("2025/26", "Harmattan") not in t.index  # CAMS missing that day


def test_sep_oct_2026_is_its_own_season():
    dates = pd.to_datetime(["2025-10-01", "2026-10-01"])
    daily = pd.DataFrame({"site": "a", "date": dates, "pm25_mean": [20, 10], "pm25_to_cutoff": [20, 10]})
    cams = pd.DataFrame({"site": "a", "date": dates, "cams_pm25": [10, 10]})
    t = sensor_vs_cams(daily, cams).set_index(["season", "period"])
    assert t.loc[("2025/26", "Sep-Nov"), "ratio_of_means"] == pytest.approx(2.0)
    assert t.loc[("2026/27", "Sep-Nov"), "ratio_of_means"] == pytest.approx(1.0)
