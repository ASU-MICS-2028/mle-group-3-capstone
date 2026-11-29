"""Build data/processed/daily_pm25.csv from immutable monthly source files."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.data import build_daily_file


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-hours", type=int, default=config.DAILY_MIN_HOURS)
    args = parser.parse_args()
    paths = sorted(config.DATA_RAW.glob("????-??_sensor_data_archive.csv"))
    if not paths:
        parser.error(f"no monthly sensor files found in {config.DATA_RAW}")
    daily = build_daily_file(paths, config.DATA_PROCESSED / "daily_pm25.csv", args.min_hours)
    print(f"Wrote {len(daily)} site-date rows to data/processed/daily_pm25.csv")


if __name__ == "__main__":
    main()
