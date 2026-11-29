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


def test_monthly_chart_orders_months_by_date_across_years(tmp_path):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import pandas as pd

    from src.eda import create_eda_figures

    # The sparse site appears first and only in a later year, which used to put
    # its months ahead of the earlier ones on a text axis.
    daily = pd.DataFrame(
        {
            "site": ["sparse", "main", "main", "main"],
            "date": ["2024-02-10", "2023-09-10", "2023-10-10", "2024-02-11"],
            "pm25_mean": [50.0, 10.0, 12.0, 60.0],
        }
    )
    figures = dict(create_eda_figures(daily, tmp_path))
    line = [l for l in figures["04_unhealthy_share_by_month"].axes[0].lines
            if l.get_label() == "main"][0]
    xs = mdates.date2num(line.get_xdata())
    assert list(xs) == sorted(xs)
    assert len(xs) == 6  # Sep 2023 .. Feb 2024, with empty months as gaps
