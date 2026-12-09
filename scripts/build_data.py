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
    parser.add_argument("--min-cut-hours", type=int, default=None,
                        help="hours before the cut-off needed for today's values (default: "
                             "same share as --min-hours; round 2 experiment C1 uses 6)")
    parser.add_argument("--out", type=Path, default=config.DAILY_PM25_FILE,
                        help="daily file to write; sites.csv goes next to it")
    parser.add_argument(
        "--merge-colocated",
        action=argparse.BooleanOptionalAction,
        default=config.MERGE_COLOCATED_SENSORS,
        help="average sensors at the same coordinates into one site (see config)",
    )
    args = parser.parse_args()
    # Skip empty months (e.g. Jul 2025): a browser download keeps them, download_data.py does not.
    paths = [p for p in sorted(config.DATA_RAW.glob("????-??_sensor_data_archive.csv")) if p.stat().st_size]
    if not paths:
        parser.error(f"no monthly sensor files found in {config.DATA_RAW}")
    daily = build_daily_file(
        paths, args.out, args.min_hours, merge_sites=args.merge_colocated,
        min_cut_hours=args.min_cut_hours,
    )
    sites = daily["site"].nunique()
    accepted = int(daily["pm25_mean"].notna().sum())
    print(
        f"Wrote {len(daily)} site-date rows ({accepted} with a valid mean, {sites} sites) "
        f"to {args.out}; sensor positions in sites.csv beside it"
    )


if __name__ == "__main__":
    main()
