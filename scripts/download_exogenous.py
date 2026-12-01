"""Fetch CAMS dust/PM2.5 and ERA5 weather per site, cut off at the decision hour."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.exogenous import build_exogenous_table


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--daily", default=config.DAILY_PM25_FILE, type=Path)
    parser.add_argument("--sites", default=config.SITES_FILE, type=Path)
    parser.add_argument("--output", default=config.EXOGENOUS_FILE, type=Path)
    args = parser.parse_args()
    daily = pd.read_csv(args.daily, parse_dates=["date"])
    sites = pd.read_csv(args.sites, dtype={"site": str})
    if daily.empty or sites.empty:
        parser.error("run scripts/build_data.py first")
    table = build_exogenous_table(sites, daily["date"].min().date(), daily["date"].max().date())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(args.output, index=False, date_format="%Y-%m-%d")
    print(
        f"Wrote {len(table)} site-date rows for {table['site'].nunique()} site keys "
        f"to {args.output.relative_to(config.ROOT)} (hours before {config.DECISION_HOUR}:00)"
    )


if __name__ == "__main__":
    main()
