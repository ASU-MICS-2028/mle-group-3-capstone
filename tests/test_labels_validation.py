"""Tests for next-day labels and time-based splits (M1)."""

import pandas as pd
import pytest

from src.labels import drop_sparse_sites, make_next_day_label
from src.validation import rolling_folds, season_split, split_summary


def _daily(site, dates, values):
    return pd.DataFrame({"site": site, "date": pd.to_datetime(dates), "pm25_mean": values})


def test_label_matches_on_date_plus_one_not_row_order():
    # 2024-01-03 is missing: row-shifting would wrongly pair Jan 2 with Jan 4.
    daily = _daily("a", ["2024-01-01", "2024-01-02", "2024-01-04", "2024-01-05"],
                   [10.0, 50.0, 60.0, 20.0])
    labelled = make_next_day_label(daily, threshold=35)

    by_date = labelled.set_index(labelled["date"].dt.strftime("%m-%d"))
    assert by_date.loc["01-01", "label"] == 1  # Jan 2 = 50
    assert pd.isna(by_date.loc["01-02", "label"])  # Jan 3 missing, NOT Jan 4
    assert by_date.loc["01-04", "label"] == 0  # Jan 5 = 20
    assert pd.isna(by_date.loc["01-05", "label"])  # no Jan 6


def test_label_is_strictly_above_threshold_and_empty_target_gives_no_label():
    daily = _daily("a", ["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"],
                   [40.0, 35.0, 35.1, float("nan")])
    labels = make_next_day_label(daily, threshold=35)["label"].tolist()
    assert labels[0] == 0  # tomorrow = 35.0 is not above 35
    assert labels[1] == 1  # tomorrow = 35.1
    assert pd.isna(labels[2])  # tomorrow's mean is missing
    assert pd.isna(labels[3])


def test_labels_never_cross_sites_and_extra_columns_are_kept():
    daily = pd.concat(
        [_daily("a", ["2024-01-01"], [10.0]), _daily("b", ["2024-01-02"], [90.0])]
    ).assign(pm25_to_cutoff=[9.0, 80.0])
    labelled = make_next_day_label(daily, threshold=35)
    assert labelled["label"].isna().all()  # a's Jan 2 does not exist; b's is not a's
    assert "pm25_to_cutoff" in labelled.columns


def test_duplicate_site_dates_are_rejected():
    daily = _daily("a", ["2024-01-01", "2024-01-01"], [1.0, 2.0])
    with pytest.raises(ValueError):
        make_next_day_label(daily)


def _labelled_range(start, end, sites=("a", "b")):
    dates = pd.date_range(start, end, freq="D")
    frames = [
        _daily(s, dates, [40.0 if d.month in (12, 1) else 10.0 for d in dates]) for s in sites
    ]
    return make_next_day_label(pd.concat(frames, ignore_index=True), threshold=35)


def test_season_split_is_ordered_purged_and_shared_across_sites():
    labelled = _labelled_range("2023-09-01", "2026-03-31")
    splits = season_split(labelled, "2024-09-01", "2025-09-01")
    train, val, test = splits["train"], splits["validation"], splits["test"]

    assert train["date"].max() < val["date"].min()
    assert val["date"].max() < test["date"].min()
    # Purge: no training label comes from the validation season, and so on.
    assert train["target_date"].max() < pd.Timestamp("2024-09-01")
    assert val["target_date"].max() < pd.Timestamp("2025-09-01")
    assert train["date"].max() == pd.Timestamp("2024-08-30")
    # Every site uses the same cut-off.
    assert train.groupby("site")["date"].max().nunique() == 1
    assert test.groupby("site")["date"].min().nunique() == 1


def test_no_test_date_is_earlier_than_any_train_date():
    splits = season_split(_labelled_range("2023-09-01", "2026-03-31"))
    assert splits["test"]["date"].min() > splits["train"]["date"].max()
    assert splits["test"]["date"].min() > splits["validation"]["date"].max()


def test_rolling_folds_expand_purge_and_skip_blocks_without_positives():
    labelled = _labelled_range("2023-09-01", "2025-08-31")
    folds = list(rolling_folds(labelled, "2024-09-01", "2025-09-01", block_months=3,
                               min_test_positives=10))

    # Only Dec-Feb has unhealthy days in this toy data, so only that block survives.
    assert [f.test_start.strftime("%Y-%m") for f in folds] == ["2024-12"]
    fold = folds[0]
    train, test = labelled.loc[fold.train_index], labelled.loc[fold.test_index]
    assert train["target_date"].max() < fold.test_start
    assert test["date"].min() >= fold.test_start
    assert test["target_date"].max() < fold.test_end
    assert fold.test_positives == int(test["label"].sum())


def test_drop_sparse_sites_and_summary():
    labelled = pd.concat(
        [_labelled_range("2024-01-01", "2024-06-30", ("big",)),
         _labelled_range("2024-01-01", "2024-01-05", ("tiny",))],
        ignore_index=True,
    )
    kept = drop_sparse_sites(labelled, min_days=100)
    assert set(kept["site"]) == {"big"}
    summary = split_summary({"train": kept.loc[kept["label"].notna()]})
    assert set(summary["site"]) == {"all", "big"}
    assert summary.loc[summary["site"] == "all", "rows"].item() == 181
