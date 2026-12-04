"""Sensor PM2.5 vs the CAMS model by site and season -> reports/sensor_vs_cams.csv (E1),
and the monthly ratio between the two modelled sites -> reports/site_ratio_monthly.csv.

Usage:  python scripts/sensor_vs_cams.py   (needs data/processed/, committed in #56)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from src import config  # noqa: E402
from src.sensor_check import monthly_site_ratio, sensor_vs_cams  # noqa: E402


def main() -> None:
    daily = pd.read_csv(config.DAILY_PM25_FILE)
    table = sensor_vs_cams(daily, pd.read_csv(config.EXOGENOUS_FILE))
    out = config.ROOT / "reports" / "sensor_vs_cams.csv"
    table.round(3).to_csv(out, index=False)
    print(table.round(2).to_string(index=False))
    print(f"Wrote {out.relative_to(config.ROOT)}")

    ratio = monthly_site_ratio(daily, "5.651_-0.186", "5.568_-0.206")
    out = config.ROOT / "reports" / "site_ratio_monthly.csv"
    ratio.round(3).to_csv(out, index=False)
    print(ratio.round(2).to_string(index=False))
    print(f"Wrote {out.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
