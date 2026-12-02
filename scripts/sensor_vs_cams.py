"""Sensor PM2.5 vs the CAMS model by site and season -> reports/sensor_vs_cams.csv (E1).

Usage:  python scripts/sensor_vs_cams.py   (needs data/processed/, committed in #56)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from src import config  # noqa: E402
from src.sensor_check import sensor_vs_cams  # noqa: E402


def main() -> None:
    table = sensor_vs_cams(pd.read_csv(config.DAILY_PM25_FILE), pd.read_csv(config.EXOGENOUS_FILE))
    out = config.ROOT / "reports" / "sensor_vs_cams.csv"
    table.round(3).to_csv(out, index=False)
    print(table.round(2).to_string(index=False))
    print(f"Wrote {out.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
