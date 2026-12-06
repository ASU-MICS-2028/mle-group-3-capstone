"""Tests for the Breathe Accra outside check (made-up numbers, no files)."""

import gzip

import numpy as np
import pandas as pd

from src import outside_check as oc


def test_counts():
    c = oc.counts([1, 1, 0, 0, 1], [1, 0, 1, 0, 1])
    assert (c["bad_days"], c["caught"], c["missed"], c["false_alarms"]) == (3, 2, 1, 1)
    assert c["recall"] == 2 / 3 and c["precision"] == 2 / 3


def test_site_table_withholds_recall_below_bars():
    rows = pd.DataFrame({"site": ["a"] * 4 + ["b"] * 4, "label": [1, 1, 0, 0] * 2,
                         "model_warn": [1, 0, 0, 0] * 2, "naive_warn": [1, 1, 1, 0] * 2})
    t = oc.site_table(rows, min_evenings=5, min_bad=1)
    assert t.loc[t["site"] == "a", "recall"].isna().all()
    pooled = t.loc[(t["site"] == "pooled") & (t["method"] == "model")].iloc[0]
    assert pooled["evenings"] == 8 and pooled["recall"] == 0.5 and not pooled["below_bar"]


def test_period_purges_context_rows_whose_next_day_is_in_main():
    d = pd.to_datetime(["2024-08-19", "2024-08-20", "2025-08-31", "2025-09-01"])
    rows = pd.DataFrame({"date": d, "target_date": d + pd.Timedelta(days=1)})
    assert list(oc.period(rows, "context")["date"]) == [pd.Timestamp("2024-08-20")]
    assert list(oc.period(rows, "main")["date"]) == [pd.Timestamp("2025-09-01")]


def test_compare_instruments_uses_shared_days_only():
    ours = pd.DataFrame({"date": [1, 2, 3], "pm25_mean": [10.0, 20.0, 40.0]})
    theirs = pd.DataFrame({"date": [2, 3, 4], "pm25_mean": [40.0, 80.0, 5.0]})
    r = oc.compare_instruments(ours, theirs)
    assert r["shared_days"] == 2 and r["ratio_theirs_to_ours"] == 2.0
    assert np.isclose(r["correlation"], 1.0) and r["share_above_35_ours"] == 0.5


class _Model:
    def predict_proba(self, x):
        p = (x["pm25_today"].to_numpy() > 35).astype(float)
        return np.column_stack([1 - p, p])


def test_scored_rows_needs_label_and_cutoff_reading():
    daily = pd.DataFrame({
        "site": "s", "date": pd.date_range("2025-09-01", periods=4).date,
        "pm25_mean": [50.0, 20.0, np.nan, 40.0],
        "pm25_to_cutoff": [50.0, np.nan, 30.0, 40.0],
        "pm25_last6h": np.nan, "pm25_peak_hour": np.nan,
    })
    rows = oc.scored_rows(daily, _Model(), {"features": ["pm25_today"], "threshold": 0.5})
    # Day 1: label from day 2 (20 -> 0). Day 2: no cut-off reading. Day 3: label 40 -> 1.
    # Day 4: no next day.
    assert list(rows["date"].dt.day) == [1, 3]
    assert list(rows["label"]) == [0, 1]
    assert list(rows["model_warn"]) == [1, 0] and list(rows["naive_warn"]) == [1, 0]


def test_daily_from_openaq_end_to_end(tmp_path):
    lines = ["location_id,sensors_id,location,datetime,lat,lon,parameter,units,value"]
    lines += [f"7,70,X,2025-09-01T{h:02d}:10:00+00:00,5.5,-0.2,pm25,ug/m3,{10 + h}" for h in range(20)]
    path = tmp_path / "f.csv.gz"
    path.write_bytes(gzip.compress("\n".join(lines).encode()))
    daily = oc.daily_from_openaq([path])
    row = daily.iloc[0]
    assert row["site"] == "openaq-7" and row["n_hours"] == 20
    assert row["pm25_mean"] == np.mean([10 + h for h in range(20)])
    assert row["pm25_to_cutoff"] == np.mean([10 + h for h in range(18)])
