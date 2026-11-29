# Data sources

All sources are public and free. No personal data. No permission or ethics approval needed.
Data files are **not committed** (see `.gitignore`); the Data lead's download script will fetch them
into `data/raw/`, and cleaning code writes to `data/processed/`.

| Role | Source | Link | Licence |
|---|---|---|---|
| Primary | sensors.AFRICA Air Quality Archive, Accra (monthly CSV files) | https://www.openafrica.net/dataset/sensorsafrica-airquality-archive-accra | CC-BY |
| Fallback | AirQo air-quality API (free key) | https://airqo.mak.ac.ug/products/api · key: https://analytics.airqo.net | see AirQo terms |
| Weather | Open-Meteo historical weather archive (no key) | https://open-meteo.com/ | CC-BY 4.0 |

## Things to know about the sensors.AFRICA files
- Column codes: **P0 = PM1, P1 = PM10, P2 = PM2.5**. P2 is the one we predict.
- Monthly files vary a lot in size (one month is 3.9 KB, another 76 MB), so some months have very
  few readings. Check completeness before relying on a month.
- Readings come from low-cost sensors, which are less accurate than reference monitors,
  especially in high humidity.

## Rules
- Files in `raw/` stay exactly as downloaded. All cleaning happens in code.
- API keys go in `.env` at the repo root, never in code or notebooks.

## Current data workflow

The downloader reads the monthly resource catalog and stores a selected date range
under `data/raw/` without changing the source bytes. The checked-in default range is
September 2023 through August 2024, which covers twelve consecutive months and the
November–February Harmattan season. It can be changed with `--start-month` and
`--end-month` on `scripts/download_data.py`.

```bash
python scripts/download_data.py
python scripts/assess_data.py
python scripts/build_data.py
python scripts/download_weather.py
```

`scripts/assess_data.py` measures raw rows, valid P2 rows, date range, and the share
of calendar days with at least one valid P2 observation for every sensor-month. It
writes `reports/data_completeness.csv`; the measurements are generated from downloaded
files and must not be hand-edited.

`scripts/build_data.py` converts source timestamps to `Africa/Accra`, keeps P2 only,
and outputs `site,date,pm25_mean,n_readings,n_hours`. A day is currently considered
adequate when readings cover at least 18 distinct local hours. This is a provisional
75% coverage rule for team review; it must be agreed before final modelling. Rows for
gaps between a sensor's first and last observed dates are retained with an empty mean.
Negative, non-numeric, and non-finite PM2.5 readings are excluded, and so are readings
above `config.PM25_MAX_VALID` (500 µg/m³, the PMS5003 sensor's effective range; provisional,
to be confirmed in the datasheet). It also writes `data/processed/sites.csv` with each
sensor's location id, coordinates and `colocation_group`. Sensors 4827, 4829 and 4831 share
one position; `--merge-colocated` averages them into one site (off by default, team decision).

The weather file comes from Open-Meteo's historical archive at the Accra coordinates
in `src/config.py`. It includes daily mean temperature, mean relative humidity,
precipitation sum, mean wind speed, and dominant wind direction. The day D weather
values are observed historical values, so they may only be used when day D has fully
elapsed before the prediction cutoff. Confirm the cutoff with the problem lead and
check all features in `docs/leakage_check.md`.
