"""Build daily Accra weather rows matching the cleaned PM2.5 date range."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.weather import fetch_daily_weather


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input", default=config.DATA_PROCESSED / "daily_pm25.csv", type=str
    )
    parser.add_argument(
        "--output", default=config.DATA_PROCESSED / "weather_daily.csv", type=str
    )
    args = parser.parse_args()
    daily = pd.read_csv(args.input, parse_dates=["date"])
    if daily.empty:
        parser.error(f"no dates found in {args.input}")
    weather = fetch_daily_weather(daily["date"].min().date(), daily["date"].max().date())
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    weather.to_csv(args.output, index=False, date_format="%Y-%m-%d")
    print(f"Wrote {len(weather)} weather dates to {args.output}")


if __name__ == "__main__":
    main()
