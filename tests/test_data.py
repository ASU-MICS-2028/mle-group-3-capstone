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

    assert list(daily.columns[:5]) == ["site", "date", "pm25_mean", "n_readings", "n_hours"]
    assert len(daily) == 3
    assert daily.loc[0, "pm25_mean"] == 15
    assert daily.loc[0, "n_readings"] == 2
    assert pd.isna(daily.loc[1, "pm25_mean"])
    assert daily.loc[1, "n_readings"] == 0
    assert pd.isna(daily.loc[2, "pm25_mean"])


def test_load_raw_drops_readings_above_the_sensor_range(tmp_path):
    from src import config

    path = tmp_path / "source.csv"
    path.write_text(
        "sensor_id;sensor_type;location;lat;lon;timestamp;value_type;value\n"
        f"7;pms5003;11;5.6;-0.2;2024-02-01T10:00:00Z;P2;{config.PM25_MAX_VALID}\n"
        f"7;pms5003;11;5.6;-0.2;2024-02-01T10:01:00Z;P2;{config.PM25_MAX_VALID + 0.1}\n"
        "7;pms5003;11;5.6;-0.2;2024-02-01T10:02:00Z;P2;999.9\n",
        encoding="utf-8",
    )

    readings = load_raw([path])

    assert readings["pm25"].tolist() == [config.PM25_MAX_VALID]


def test_site_metadata_groups_sensors_at_the_same_coordinates():
    from src.data import site_metadata

    readings = pd.DataFrame(
        {
            "site": ["a", "b", "c", "a"],
            "location": [1, 2, 3, 1],
            "lat": [5.6511, 5.6512, 5.568, 5.6511],
            "lon": [-0.186, -0.186, -0.206, -0.186],
        }
    )

    sites = site_metadata(readings)

    assert sites["site"].tolist() == ["a", "b", "c"]
    assert sites["colocation_group"].tolist() == ["5.651_-0.186", "5.651_-0.186", "5.568_-0.206"]


def test_merge_colocated_averages_valid_means_and_keeps_lone_sites():
    from src.data import merge_colocated

    day1, day2 = pd.Timestamp("2024-01-01").date(), pd.Timestamp("2024-01-02").date()
    daily = pd.DataFrame(
        {
            "site": ["a", "b", "c", "a", "b"],
            "date": [day1, day1, day1, day2, day2],
            "pm25_mean": [10.0, 20.0, 50.0, float("nan"), 30.0],
            "n_readings": [100, 120, 90, 5, 110],
            "n_hours": [20, 22, 19, 2, 21],
        }
    )
    sites = pd.DataFrame({"site": ["a", "b", "c"], "colocation_group": ["a+b", "a+b", "c"]})

    merged = merge_colocated(daily, sites)

    assert merged["site"].tolist() == ["a+b", "a+b", "c"]
    assert merged["pm25_mean"].tolist() == [15.0, 30.0, 50.0]
    assert merged["n_readings"].tolist() == [220, 115, 90]
    assert merged["n_hours"].tolist() == [22, 21, 19]


def test_build_daily_file_writes_sites_and_can_merge(tmp_path):
    from src.data import build_daily_file

    rows = ["sensor_id;sensor_type;location;lat;lon;timestamp;value_type;value"]
    for sensor, value in [("1", 10), ("2", 30), ("3", 40)]:
        lat, lon = ("5.651", "-0.186") if sensor != "3" else ("5.568", "-0.206")
        for hour in range(2):
            reading = value + 2 * hour  # real sensors vary hour to hour
            rows.append(
                f"{sensor};pms5003;{sensor};{lat};{lon};2024-01-01T{hour:02d}:10:00Z;P2;{reading}"
            )
    path = tmp_path / "2024-01_sensor_data_archive.csv"
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")

    separate = build_daily_file(
        [path], tmp_path / "out" / "daily.csv", min_hours=2, merge_sites=False
    )
    merged = build_daily_file([path], None, min_hours=2, merge_sites=True)

    sites = pd.read_csv(tmp_path / "out" / "sites.csv", dtype={"site": str})
    assert sites["colocation_group"].tolist() == ["5.651_-0.186", "5.651_-0.186", "5.568_-0.206"]
    assert sorted(separate["site"]) == ["1", "2", "3"]
    assert dict(zip(merged["site"], merged["pm25_mean"])) == {"5.651_-0.186": 21.0,
                                                               "5.568_-0.206": 41.0}


def _hourly_readings(site, day, values_by_hour):
    hours = pd.to_datetime([f"{day}T{h:02d}:15:00" for h in values_by_hour]).tz_localize(
        "Africa/Accra"
    )
    return pd.DataFrame(
        {
            "site": site,
            "date": pd.Timestamp(day).date(),
            "hour": hours.floor("h"),
            "pm25": list(values_by_hour.values()),
        }
    )


def test_cutoff_columns_use_only_hours_before_the_decision_hour():
    values = {h: 10.0 for h in range(24)}
    values.update({12: 20.0, 13: 20.0, 14: 20.0, 15: 20.0, 16: 20.0, 17: 50.0})
    base = daily_aggregate(_hourly_readings("a", "2024-01-01", values), min_hours=18,
                           decision_hour=18)
    # Changing readings at or after 18:00 must not change any cut-off value.
    later = {**values, **{h: 400.0 for h in range(18, 24)}}
    changed = daily_aggregate(_hourly_readings("a", "2024-01-01", later), min_hours=18,
                              decision_hour=18)

    row = base.iloc[0]
    assert row["n_hours_to_cutoff"] == 18
    assert row["pm25_to_cutoff"] == (12 * 10 + 5 * 20 + 50) / 18
    assert row["pm25_last6h"] == (5 * 20 + 50) / 6
    assert row["pm25_peak_hour"] == 50
    for column in ["pm25_to_cutoff", "pm25_last6h", "pm25_peak_hour"]:
        assert changed.iloc[0][column] == row[column]
    assert changed.iloc[0]["pm25_mean"] != row["pm25_mean"]


def test_cutoff_columns_blank_when_morning_coverage_is_too_low():
    values = {h: 10.0 + h % 2 for h in range(10, 24)}  # only 8 hours before 18:00
    daily = daily_aggregate(_hourly_readings("a", "2024-01-01", values), min_hours=12,
                            decision_hour=18)
    assert pd.isna(daily.iloc[0]["pm25_to_cutoff"])  # needs ceil(12 * 18 / 24) = 9
    assert daily.iloc[0]["pm25_mean"] == 10.5


def test_min_cut_hours_relaxes_only_the_cutoff_values():
    """Round 2 (C1): 8 hours before 18:00 give a value with min_cut_hours=6; label input unchanged."""
    values = {h: 10.0 + h % 2 for h in range(10, 24)}
    strict = daily_aggregate(_hourly_readings("a", "2024-01-01", values), min_hours=12)
    relaxed = daily_aggregate(_hourly_readings("a", "2024-01-01", values), min_hours=12,
                              min_cut_hours=6)
    assert pd.isna(strict.iloc[0]["pm25_to_cutoff"])
    assert relaxed.iloc[0]["pm25_to_cutoff"] == 10.5  # hours 10-17 only
    assert relaxed.iloc[0]["pm25_mean"] == strict.iloc[0]["pm25_mean"]
    fewer = daily_aggregate(_hourly_readings("a", "2024-01-01", {h: 9.0 for h in range(13, 24)}),
                            min_hours=12, min_cut_hours=6)  # 5 hours before 18:00
    assert pd.isna(fewer.iloc[0]["pm25_to_cutoff"])


def test_merge_colocated_drops_a_sensor_that_disagrees_with_the_group():
    from src.data import merge_colocated

    day = pd.Timestamp("2024-01-01").date()
    daily = pd.DataFrame(
        {
            "site": ["a", "b", "c"],
            "date": [day] * 3,
            "pm25_mean": [20.0, 22.0, 80.0],  # c is far from the median of 22
            "n_readings": [100, 100, 100],
            "n_hours": [24, 24, 24],
        }
    )
    sites = pd.DataFrame({"site": ["a", "b", "c"], "colocation_group": ["g", "g", "g"]})

    merged = merge_colocated(daily, sites, max_abs_dev=5, max_rel_dev=0.3)

    assert merged.loc[0, "pm25_mean"] == 21.0
    assert merged.loc[0, "n_sensors"] == 2


def test_stuck_at_zero_sensor_day_is_blanked_and_flagged():
    values = {h: 0.0 for h in range(24)}
    values[3] = 12.0  # a few non-zero readings do not rescue a stuck day
    daily = daily_aggregate(_hourly_readings("a", "2026-05-01", values), min_hours=18)
    assert pd.isna(daily.iloc[0]["pm25_mean"])
    assert pd.isna(daily.iloc[0]["pm25_to_cutoff"])
    assert "stuck_zero" in daily.iloc[0]["qc_flag"]


def test_flatline_sensor_day_is_blanked_but_normal_day_is_kept():
    flat = daily_aggregate(_hourly_readings("a", "2026-05-01", {h: 15.0 for h in range(24)}),
                           min_hours=18)
    normal = daily_aggregate(
        _hourly_readings("a", "2026-05-01", {h: 15.0 + (h % 3) for h in range(24)}), min_hours=18
    )
    assert pd.isna(flat.iloc[0]["pm25_mean"]) and "flatline" in flat.iloc[0]["qc_flag"]
    assert normal.iloc[0]["pm25_mean"] == 16.0 and normal.iloc[0]["qc_flag"] == ""


def test_fault_after_cutoff_does_not_remove_decision_time_values():
    values = {h: 20.0 + (h % 2) for h in range(18)}
    values.update({h: 0.0 for h in range(18, 24)})
    values.update({h: 0.0 for h in range(6)})  # zeros, but under half of pre-cut-off hours
    daily = daily_aggregate(_hourly_readings("a", "2026-05-01", values), min_hours=18)
    row = daily.iloc[0]
    assert pd.notna(row["pm25_to_cutoff"])  # judged on pre-18:00 readings only


def test_cross_site_spike_is_blanked_but_regional_episode_is_kept():
    from src.data import flag_cross_site_spikes

    day1, day2 = pd.Timestamp("2026-09-17").date(), pd.Timestamp("2024-01-10").date()
    daily = pd.DataFrame(
        {
            "site": ["a", "b", "a", "b"],
            "date": [day1, day1, day2, day2],
            "pm25_mean": [263.0, 11.0, 95.0, 80.0],  # day2: both high (Harmattan)
            "pm25_to_cutoff": [250.0, 12.0, 90.0, 78.0],
            "pm25_last6h": [240.0, 12.0, 88.0, 75.0],
            "pm25_peak_hour": [300.0, 15.0, 120.0, 100.0],
            "qc_flag": ["", "", "", ""],
        }
    )
    sites = pd.DataFrame({"site": ["a", "b"], "colocation_group": ["p1", "p2"]})

    out = flag_cross_site_spikes(daily, sites, ratio=4, min_diff=30)

    assert pd.isna(out.loc[0, "pm25_mean"]) and pd.isna(out.loc[0, "pm25_to_cutoff"])
    assert out.loc[0, "qc_flag"] == "spike;spike_cutoff"
    assert out.loc[2:, "pm25_mean"].tolist() == [95.0, 80.0]
    assert out.loc[1, "qc_flag"] == ""
