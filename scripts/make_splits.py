"""Label the daily table, split it by season, and record the split and fold dates.

Writes reports/split_summary.csv (rows and positives per split and site) and
reports/rolling_folds.csv (the folds M5 will use), and prints both.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.labels import drop_sparse_sites, make_next_day_label
from src.validation import rolling_folds, season_split, split_summary

REPORTS = config.ROOT / "reports"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daily", default=config.DAILY_PM25_FILE, type=Path)
    parser.add_argument("--fold-months", default=3, type=int)
    args = parser.parse_args()

    labelled = drop_sparse_sites(make_next_day_label(pd.read_csv(args.daily)))
    splits = season_split(labelled)
    summary = split_summary(splits)

    tune_rows = pd.concat([splits["train"], splits["validation"]], ignore_index=True)
    folds = list(
        rolling_folds(
            tune_rows,
            first_test_start=pd.Timestamp(config.VALIDATION_START) - pd.DateOffset(months=6),
            end=config.TEST_START,
            block_months=args.fold_months,
        )
    )
    fold_table = pd.DataFrame(
        {
            "fold": [f.number for f in folds],
            "train_last_date": [tune_rows.loc[f.train_index, "date"].max().date() for f in folds],
            "test_start": [f.test_start.date() for f in folds],
            "test_end_exclusive": [f.test_end.date() for f in folds],
            "train_rows": [len(f.train_index) for f in folds],
            "test_rows": [len(f.test_index) for f in folds],
            "test_positives": [f.test_positives for f in folds],
        }
    )

    REPORTS.mkdir(exist_ok=True)
    summary.to_csv(REPORTS / "split_summary.csv", index=False)
    fold_table.to_csv(REPORTS / "rolling_folds.csv", index=False)
    pd.set_option("display.width", 140)
    print(f"Sites kept: {sorted(labelled['site'].unique())}")
    print(f"Season split (validation from {config.VALIDATION_START}, test from {config.TEST_START}):")
    print(summary.to_string(index=False))
    print(f"\nRolling folds inside train + validation ({args.fold_months}-month blocks, "
          f"blocks with < {config.MIN_FOLD_POSITIVES} positives skipped):")
    print(fold_table.to_string(index=False))
    print("\nWrote reports/split_summary.csv and reports/rolling_folds.csv")


if __name__ == "__main__":
    main()
