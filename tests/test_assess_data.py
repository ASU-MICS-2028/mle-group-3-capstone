"""Tests for measured per-sensor completeness rows."""

import pandas as pd

from scripts.assess_data import assess_file


def test_assess_file_reports_p2_coverage_and_non_p2_rows(tmp_path):
    path = tmp_path / "2024-01_sensor_data_archive.csv"
    pd.DataFrame(
        [
            {"sensor_id": 10, "timestamp": "2024-01-01T00:00:00Z", "value_type": "P2", "value": 5},
            {"sensor_id": 10, "timestamp": "2024-01-02T00:00:00Z", "value_type": "P1", "value": 9},
            {"sensor_id": 10, "timestamp": "2024-01-02T00:05:00Z", "value_type": "P2", "value": -1},
            {"sensor_id": 11, "timestamp": "not-a-date", "value_type": "P2", "value": 8},
        ]
    ).to_csv(path, sep=";", index=False)

    rows = assess_file(path)
    sensor_10 = next(row for row in rows if row["sensor_id"] == "10")
    sensor_11 = next(row for row in rows if row["sensor_id"] == "11")

    assert sensor_10["rows"] == 3
    assert sensor_10["p2_rows"] == 1
    assert sensor_10["days_with_p2"] == 1
    assert sensor_10["p2_day_coverage"] == 1 / 31
    assert sensor_11["rows"] == 1
    assert sensor_11["p2_rows"] == 0
    assert sensor_11["first_local_date"] == ""
