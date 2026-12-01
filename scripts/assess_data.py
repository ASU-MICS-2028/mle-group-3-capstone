"""Write measured monthly sensor coverage to reports/data_completeness.csv."""

from __future__ import annotations

import argparse
import calendar
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config


def assess_file(path: Path) -> list[dict]:
    """Summarise rows and valid P2 date coverage for each sensor in one month."""
    try:
        year, month = map(int, path.name.split("_", maxsplit=1)[0].split("-"))
    except (ValueError, IndexError) as error:
        raise ValueError(f"Expected YYYY-MM prefix in {path.name}") from error
    expected_days = calendar.monthrange(year, month)[1]
    states: dict[str, dict] = defaultdict(
        lambda: {"rows": 0, "p2_rows": 0, "dates": set(), "first": None, "last": None}
    )
    columns = ["sensor_id", "timestamp", "value_type", "value"]
    for chunk in pd.read_csv(
        path, sep=";", usecols=columns, chunksize=250_000, low_memory=False
    ):
        chunk = chunk.dropna(subset=["sensor_id"])
        chunk["sensor_id"] = chunk["sensor_id"].astype(str)
        timestamps = pd.to_datetime(chunk["timestamp"], utc=True, errors="coerce")
        chunk["local_date"] = timestamps.dt.tz_convert(config.TIMEZONE).dt.date
        chunk["is_p2"] = chunk["value_type"].astype("string").str.upper() == config.PM25_VALUE_TYPE
        chunk["numeric_value"] = pd.to_numeric(chunk["value"], errors="coerce")
        for sensor_id, rows in chunk.groupby("sensor_id", sort=False):
            state = states[sensor_id]
            state["rows"] += len(rows)
            valid_p2 = rows.loc[
                rows["local_date"].notna()
                & rows["is_p2"]
                & rows["numeric_value"].notna()
                & np.isfinite(rows["numeric_value"])
                & (rows["numeric_value"] >= 0)
            ]
            state["p2_rows"] += len(valid_p2)
            state["dates"].update(valid_p2["local_date"])
            valid_dates = rows["local_date"].dropna()
            if not valid_dates.empty:
                first = valid_dates.min()
                last = valid_dates.max()
                state["first"] = first if state["first"] is None else min(state["first"], first)
                state["last"] = last if state["last"] is None else max(state["last"], last)

    file_bytes = path.stat().st_size
    output = []
    for sensor_id, state in sorted(states.items()):
        days = len(state["dates"])
        output.append(
            {
                "month": f"{year:04d}-{month:02d}",
                "sensor_id": sensor_id,
                "file": path.name,
                "file_bytes": file_bytes,
                "rows": state["rows"],
                "p2_rows": state["p2_rows"],
                "first_local_date": state["first"].isoformat() if state["first"] else "",
                "last_local_date": state["last"].isoformat() if state["last"] else "",
                "days_with_p2": days,
                "expected_days": expected_days,
                "p2_day_coverage": days / expected_days,
            }
        )
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=config.DATA_RAW)
    parser.add_argument(
        "--output", type=Path, default=config.ROOT / "reports" / "data_completeness.csv"
    )
    args = parser.parse_args()
    # Skip empty months (e.g. Jul 2025): a browser download keeps them, download_data.py does not.
    paths = [p for p in sorted(args.raw_dir.glob("????-??_sensor_data_archive.csv")) if p.stat().st_size]
    if not paths:
        parser.error(f"no monthly sensor files found in {args.raw_dir}")
    records = [record for path in paths for record in assess_file(path)]
    frame = pd.DataFrame(records).sort_values(["month", "sensor_id"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(args.output, index=False, float_format="%.6f")
    print(f"Wrote {len(frame)} sensor-month rows to {args.output}")


if __name__ == "__main__":
    main()
