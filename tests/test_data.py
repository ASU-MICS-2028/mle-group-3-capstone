"""Tests for the source-data contract and daily aggregation rules."""

import pandas as pd

from src.data import daily_aggregate, load_raw


def test_load_raw_keeps_only_valid_p2_and_converts_dates(tmp_path):
    path = tmp_path / "source.csv"
    path.write_text(
        "sensor_id;sensor_type;location;lat;lon;timestamp;value_type;value\n"
        "7;pms5003;11;5.6;-0.2;2024-02-01T23:30:00-02:00;P2;12\n"
        "7;pms5003;11;5.6;-0.2;2024-02-01T23:30:00-02:00;P1;99\n"
        "7;pms5003;11;5.6;-0.2;2024-02-01T23:31:00-02:00;P2;-1\n"
        "7;pms5003;11;5.6;-0.2;bad timestamp;P2;14\n",
        encoding="utf-8",
    )

    readings = load_raw([path])

    assert len(readings) == 1
    assert readings.loc[0, "site"] == "7"
    assert readings.loc[0, "date"].isoformat() == "2024-02-02"
    assert readings.loc[0, "pm25"] == 12


def test_daily_aggregate_has_one_row_per_date_and_blanks_low_coverage():
    readings = pd.DataFrame(
        {
            "site": ["a", "a", "a"],
            "date": [pd.Timestamp("2024-01-01").date(), pd.Timestamp("2024-01-01").date(),
                     pd.Timestamp("2024-01-03").date()],
            "hour": pd.to_datetime(
                ["2024-01-01T00:00:00Z", "2024-01-01T02:00:00Z", "2024-01-03T00:00:00Z"]
            ),
            "pm25": [10.0, 20.0, 30.0],
        }
    )

    daily = daily_aggregate(readings, min_hours=2)

    assert list(daily.columns) == ["site", "date", "pm25_mean", "n_readings", "n_hours"]
    assert len(daily) == 3
    assert daily.loc[0, "pm25_mean"] == 15
    assert daily.loc[0, "n_readings"] == 2
    assert pd.isna(daily.loc[1, "pm25_mean"])
    assert daily.loc[1, "n_readings"] == 0
    assert pd.isna(daily.loc[2, "pm25_mean"])
