"""Tests for leakage-safe adjacent-day pairs used by the persistence diagnostic."""

import pandas as pd

from src.eda import make_next_day_pairs


def test_next_day_pairs_require_adjacent_dates_within_site():
    daily = pd.DataFrame(
        {
            "site": ["a", "a", "a", "b", "b"],
            "date": ["2024-01-01", "2024-01-02", "2024-01-04", "2024-01-01", "2024-01-02"],
            "pm25_mean": [10.0, 11.0, 15.0, 20.0, 21.0],
        }
    )

    pairs = make_next_day_pairs(daily)

    assert len(pairs) == 2
    assert pairs[["pm25_today", "pm25_tomorrow"]].values.tolist() == [[10.0, 11.0], [20.0, 21.0]]
