# Data sources

All sources are public and free. No personal data. No permission or ethics approval needed.
The raw monthly files (about 2 GB) are **not committed**; `scripts/download_data.py` fetches them
into `data/raw/`. The small built files in `data/processed/` (about 4 MB) **are committed**, so the
splits, models, notebooks and app run without downloading anything. They were rebuilt from the
raw files on 1 Dec 2026 and reproduce the committed results exactly.

| Role | Source | Link | Licence |
|---|---|---|---|
| Primary | sensors.AFRICA Air Quality Archive, Accra (monthly CSV files) | https://www.openafrica.net/dataset/sensorsafrica-airquality-archive-accra | CC-BY |
| Fallback | AirQo air-quality API (free key) | https://airqo.mak.ac.ug/products/api · key: https://analytics.airqo.net | see AirQo terms |
| Weather | Open-Meteo historical weather archive (no key) | https://open-meteo.com/ | CC-BY 4.0 |
| Outside check only | Breathe Accra network (Clarity sensors) via OpenAQ's public archive (no key), location ids 3025580 to 3025594 | https://explore.openaq.org/locations/3025587 · archive: https://openaq-data-archive.s3.amazonaws.com/ | CC0 1.0 (all 15 sites, checked on explore.openaq.org on 4 Dec 2026) |

**Breathe Accra (outside check).** Never used for training. `python scripts/download_breathe_accra.py`
saves one gzipped CSV per site and day to `data/raw/openaq/<location id>/`, byte for byte, and
skips files already there. The rules for the check were written before the download:
`docs/breathe_accra_check.md`.

## Things to know about the sensors.AFRICA files
- Column codes: **P0 = PM1, P1 = PM10, P2 = PM2.5**. P2 is the one we predict.
- Monthly files vary a lot in size (one month is 3.9 KB, another 76 MB), so some months have very
  few readings. Check completeness before relying on a month.
- Readings come from low-cost sensors, which are less accurate than reference monitors,
  especially in high humidity.
- **The older months (Nov 2019 to Mar 2021) are different.** They hold one instrument only:
  sensor 1495, a BAM 1020 reference-grade monitor at 5.58, -0.17, one reading per hour. They
  are used only by the more-data experiment (T1, `reports/experiments/`), never by the main
  pipeline. Built file (committed): `data/processed/daily_pm25_2019_2021.csv`, 408 days with
  a valid mean. To rebuild it, download the 17 months by browser into
  `data/raw_2019_2021/YYYY-MM_sensor_data_archive.csv`, then run
  `python -c "from pathlib import Path; from src.data import build_daily_file; build_daily_file(sorted(Path('data/raw_2019_2021').glob('*.csv')), 'data/processed/daily_pm25_2019_2021.csv', sites_path='data/interim/sites_2019_2021.csv')"`.

## Rules
- Files in `raw/` stay exactly as downloaded. All cleaning happens in code.
- API keys go in `.env` at the repo root, never in code or notebooks.

## Current data workflow

The downloader reads the monthly resource catalog and stores a selected date range
under `data/raw/` without changing the source bytes. The checked-in default range is
September 2023 through October 2026, which covers three November–February Harmattan
seasons. It can be changed with `--start-month` and
`--end-month` on `scripts/download_data.py`.

```bash
python scripts/download_data.py
python scripts/assess_data.py
python scripts/build_data.py
python scripts/download_exogenous.py
```

`scripts/assess_data.py` measures raw rows, valid P2 rows, date range, and the share
of calendar days with at least one valid P2 observation for every sensor-month. It
writes `reports/data_completeness.csv`; the measurements are generated from downloaded
files and must not be hand-edited.

`scripts/build_data.py` converts source timestamps to `Africa/Accra`, keeps P2 only,
and outputs `site,date,pm25_mean,n_readings,n_hours`. A day counts only when
readings cover at least 18 distinct local hours (75%), the completeness rule the US EPA
uses for 24-hour PM2.5 averages (40 CFR Part 50, Appendix N). Rows for
gaps between a sensor's first and last observed dates are retained with an empty mean.
Negative, non-numeric, and non-finite PM2.5 readings are excluded, and so are readings
above `config.PM25_MAX_VALID` (500 µg/m³, the top of the PMS5003 sensor's effective range; every PM2.5
row in the archive comes from a PMS5003, `docs/datasheet.md` §3). It also writes `data/processed/sites.csv` with each
sensor's location id, coordinates and `colocation_group`.

**Co-located sensors.** 4827, 4829, 4831 (and from late 2025, 4947, 4948, 4950) share one
position and read almost the same values. By default they are averaged into one site named
after the position (`5.651_-0.186`) after a fault check: with 3+ sensors reporting, a sensor more than
max(5 µg/m³, 30%) from the group median is dropped for that day. `n_sensors` records how
many contributed. Use `--no-merge-colocated` to keep sensors apart.

**Sensor fault checks** (before merging; reason recorded per sensor-day in `qc_flag`, and
merged rows count them in `n_flagged`):
- `stuck_zero`: over half of a day's readings are exactly 0 (`config.QC_MAX_ZERO_SHARE`).
  Sensor 4829 did this for most of Dec 2024 – Mar 2025 and parts of 2026; 4831 for Apr–Oct 2026.
- `flatline`: hourly means barely move (`config.QC_MIN_HOURLY_STD`).
- `spike`: more than 4× and 30 µg/m³ above the other position on the same day
  (`config.QC_SPIKE_RATIO`, `QC_SPIKE_MIN_DIFF`). Caught 4831 reading 145–339 in Sep 2026
  while the other position and CAMS read about 15. No Harmattan day was flagged.
Full-day and decision-time values are checked separately, each from its own hours, so the
checks cannot leak post-cut-off information into features. The `_cutoff` suffix marks the
decision-time version of a flag.

**Decision-time columns.** `pm25_to_cutoff`, `pm25_last6h`, `pm25_peak_hour` and
`n_hours_to_cutoff` use only readings in hours starting before `config.DECISION_HOUR`
(proposed 18:00) on that day. These are what a user deciding in the evening can know.

**Outside drivers.** `scripts/download_exogenous.py` writes `data/processed/exogenous_daily.csv`:
CAMS PM2.5, dust and aerosol optical depth, and ERA5 humidity, temperature, dew point, rain
and wind (as u/v vectors), averaged over the same pre-cut-off hours at each sensor position.
Source: Open-Meteo (CAMS © ECMWF/Copernicus; ERA5 © ECMWF), free for non-commercial use.

**Period.** The default range is September 2023 to October 2026. April–September 2025
files are empty or near-empty in the archive and are skipped, so the data covers three
Harmattan seasons: 2023/24, 2024/25 and 2025/26.

The weather file comes from Open-Meteo's historical archive at the Accra coordinates
in `src/config.py`. It includes daily mean temperature, mean relative humidity,
precipitation sum, mean wind speed, and dominant wind direction. The day D weather
values are observed historical values, so they may only be used when day D has fully
elapsed before the prediction cutoff. Confirm the cutoff with the problem lead and
check all features in `docs/leakage_check.md`.
