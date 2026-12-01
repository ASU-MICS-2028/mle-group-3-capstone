"""Time-based splits: one fixed season split and rolling folds.

Rules every split here follows:

* Split by date, never at random. All sites share the same cut-off dates, so no
  site's future is used to predict another site's past.
* Purge at each boundary. A row for day D carries the label of D + horizon. The
  last ``horizon`` training days therefore have labels that fall in the next
  period; they are dropped so no training label comes from the evaluation period.
* Rows without a label are dropped (they cannot be trained on or scored).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

import pandas as pd

from src import config

SPLIT_NAMES = ("train", "validation", "test")


def _require(frame: pd.DataFrame) -> pd.DataFrame:
    missing = {"site", "date", "target_date", "label"}.difference(frame.columns)
    if missing:
        raise ValueError(f"expected labelled rows (src.labels); missing {sorted(missing)}")
    out = frame.loc[frame["label"].notna()].copy()
    out["date"] = pd.to_datetime(out["date"])
    out["target_date"] = pd.to_datetime(out["target_date"])
    return out


def season_split(
    labelled: pd.DataFrame,
    validation_start: str | pd.Timestamp = config.VALIDATION_START,
    test_start: str | pd.Timestamp = config.TEST_START,
) -> dict[str, pd.DataFrame]:
    """Split labelled rows into train / validation / test by date.

    A row belongs to the period containing its ``date``, and is purged if its
    ``target_date`` falls in a later period. Returns a dict keyed by
    ``SPLIT_NAMES``.
    """
    rows = _require(labelled)
    val_start, test_begin = pd.Timestamp(validation_start), pd.Timestamp(test_start)
    if not val_start < test_begin:
        raise ValueError("validation_start must be before test_start")
    train = rows.loc[(rows["date"] < val_start) & (rows["target_date"] < val_start)]
    validation = rows.loc[
        (rows["date"] >= val_start) & (rows["date"] < test_begin) & (rows["target_date"] < test_begin)
    ]
    test = rows.loc[rows["date"] >= test_begin]
    return {
        name: part.reset_index(drop=True)
        for name, part in zip(SPLIT_NAMES, (train, validation, test))
    }


@dataclass(frozen=True)
class Fold:
    """One rolling-origin fold: train on everything before ``test_start``."""

    number: int
    test_start: pd.Timestamp
    test_end: pd.Timestamp  # exclusive
    train_index: pd.Index
    test_index: pd.Index
    test_positives: int


def rolling_folds(
    labelled: pd.DataFrame,
    first_test_start: str | pd.Timestamp,
    end: str | pd.Timestamp,
    block_months: int = 3,
    min_test_positives: int = config.MIN_FOLD_POSITIVES,
    min_train_rows: int = 60,
) -> Iterator[Fold]:
    """Yield expanding-window folds over ``[first_test_start, end)``.

    Each fold trains on all rows dated before the block (purged so no training
    label falls inside the block) and tests on rows dated inside the block whose
    label also falls inside it. Blocks with fewer than ``min_test_positives``
    unhealthy days are skipped, as are folds with too little training data.
    Indices refer to ``labelled``'s index, for use with ``.loc``.

    Use it inside the training period for tuning (e.g. 2023/24 + 2024/25 with
    blocks in 2024/25); never let a block reach ``config.TEST_START``.
    """
    rows = _require(labelled)
    start, stop = pd.Timestamp(first_test_start), pd.Timestamp(end)
    if block_months < 1:
        raise ValueError("block_months must be at least 1")
    number = 0
    block_start = start
    while block_start < stop:
        block_end = min(block_start + pd.DateOffset(months=block_months), stop)
        train = rows.loc[(rows["date"] < block_start) & (rows["target_date"] < block_start)]
        test = rows.loc[
            (rows["date"] >= block_start)
            & (rows["date"] < block_end)
            & (rows["target_date"] < block_end)
        ]
        positives = int(test["label"].sum())
        if len(train) >= min_train_rows and positives >= min_test_positives:
            number += 1
            yield Fold(number, block_start, block_end, train.index, test.index, positives)
        block_start = block_end


def split_summary(splits: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per split and site (plus an "all" row): dates, rows, positives, rate."""
    records = []
    for name, part in splits.items():
        groups = [("all", part)] + [(site, rows) for site, rows in part.groupby("site")]
        for site, rows in groups:
            records.append(
                {
                    "split": name,
                    "site": site,
                    "first_date": rows["date"].min().date() if len(rows) else None,
                    "last_date": rows["date"].max().date() if len(rows) else None,
                    "rows": len(rows),
                    "positives": int(rows["label"].sum()) if len(rows) else 0,
                    "positive_rate": round(float(rows["label"].mean()), 3) if len(rows) else None,
                }
            )
    return pd.DataFrame(records)
