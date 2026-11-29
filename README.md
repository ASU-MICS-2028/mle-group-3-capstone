# AirWatch Accra

AirWatch Accra aims to warn people about unhealthy air in Greater Accra.
It will predict whether tomorrow's average PM2.5 will be above **35 µg/m³** at each sensor site.
A school leader or district health officer could use the warning to move outdoor activities indoors.

## Project details

- **Course:** ICS553 Machine Learning Essentials, Ashesi University, Fall 2026.
- **Team:** Eric (problem lead), Clifford (data lead), Mubarak (modelling lead), and Kobina (ethics and documentation lead).
- **Study area:** Greater Accra. Lagos is a stretch goal only.
- **Current status:** The data download, cleaning, weather, and EDA steps are available. The modelling pipeline and Streamlit app are still being built.

False negatives are the most serious error. A false negative means the model misses an unhealthy-air day. The team will prioritise recall while keeping precision useful.

## Dataset

The main source is the [sensors.AFRICA Accra air quality archive](https://open.africa/dataset/sensorsafrica-airquality-archive-accra). It contains low-cost sensor readings. The archive uses `P2` for PM2.5, `P1` for PM10, and `P0` for PM1. The source is listed as Creative Commons Attribution. See [data/README.md](data/README.md) for source details and use notes.

The default study period is **September 2023 through August 2024**. It contains 12 consecutive monthly files and includes November through February, the project's Harmattan period. Change the period with `--start-month` and `--end-month` when running the download script.

The downloaded source files are kept in `data/raw/`. The scripts do not change them. The files are large, so Git ignores them. Anyone can download them again with the commands below.

The current coverage report lists 94 sensor-month rows. Four main PM2.5 sensors (4827, 4829, 4831, and 4833) have readings in all 12 months. Sensor 4847 has much less usable data. These figures describe the current selected period. Run the assessment script again to refresh them.

### Files made by the data pipeline

| File | What it contains |
|---|---|
| `reports/data_completeness.csv` | Row counts, date range, and days with PM2.5 readings for each sensor and month. |
| `data/processed/daily_pm25.csv` | One row per sensor and date. Columns are `site`, `date`, `pm25_mean`, `n_readings`, and `n_hours`. |
| `data/processed/weather_daily.csv` | One row per date. It includes temperature in °C, relative humidity in percent, rainfall in mm, wind speed in km/h, and wind direction in degrees. |

Weather comes from the [Open-Meteo historical weather archive](https://open-meteo.com/en/docs/historical-weather-api). The script uses Accra coordinates and Accra dates. It does not need an API key.

The current daily coverage rule requires readings in at least **18 distinct local hours**. This is a provisional rule. The team must agree on it before final modelling. Days that do not meet the rule keep an empty PM2.5 mean.

## Planned machine learning steps

The team will use this process:

1. **Download the data.** Get the monthly Accra sensor files from the public archive.
2. **Check coverage.** Count readings by sensor and month. Look for missing dates and weak sensor coverage.
3. **Clean the readings.** Keep PM2.5 readings, convert timestamps to Accra time, remove invalid values, and calculate daily averages.
4. **Prepare weather features.** Get one weather row for each Accra date. The modelling code can join it to PM2.5 by date.
5. **Create the target.** For each site and day, set the target to 1 if the next day's 24-hour PM2.5 average is above 35 µg/m³. Otherwise set it to 0.
6. **Choose safe inputs.** Use only information that would be available at the time the warning is made. The exact prediction cutoff still needs to be set. Full-day readings for today may not be available during today's evening.
7. **Split by time.** Train on earlier dates and test on later dates. Do not shuffle dates at random.
8. **Train and compare models.** The plan is to compare a simple “tomorrow is like today” baseline with logistic regression, a decision tree, a random forest, gradient boosting, and an SVM.
9. **Check mistakes.** Measure recall and precision. Pay special attention to missed unhealthy days.
10. **Save and explain the model.** The planned work includes a saved model, a Streamlit app, and plain-language notes about its limits.

The download, coverage check, cleaning, and weather retrieval steps are available on this branch. The weather file is ready to join by date, but the model feature join is not built yet. Steps 5–10 depend on modelling and app work that is not yet in this checkout. The team must resolve the prediction cutoff before it can approve the input features.

## Setup

Use Python 3 and create a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
```

On Windows, activate it with:

```powershell
.venv\Scripts\Activate.ps1
```

Install the packages:

```bash
python -m pip install -r requirements.txt
```

## Run the current data pipeline

Run these commands from the repository root:

```bash
python scripts/download_data.py
python scripts/assess_data.py
python scripts/build_data.py
python scripts/download_weather.py
python scripts/create_eda_figures.py
```

The download command uses the default September 2023–August 2024 period. To choose another period, pass months in `YYYY-MM` format:

```bash
python scripts/download_data.py --start-month 2023-09 --end-month 2024-08
```

Add `--force` to download the selected files again. Raw and processed data stay out of Git. The completeness CSV and EDA figures are saved in `reports/`.

## Explore the data

Open the notebook from the repository root:

```bash
jupyter notebook notebooks/01_eda.ipynb
```

The notebook creates six charts. They show missing days, PM2.5 levels, days above the threshold, monthly patterns, Harmattan and other months, and how one day's PM2.5 relates to the next day's. These charts describe the data. They do not show model performance.

The generated charts are in `reports/figures/`. The notebook uses shared functions from `src/eda.py`.

## Run tests

```bash
python -m pytest -q
```

## Project layout

| Path | Purpose |
|---|---|
| `src/` | Shared data, weather, configuration, and EDA code. |
| `scripts/` | Commands for downloading, checking, and building data. |
| `notebooks/` | Numbered notebooks that use code from `src/`. |
| `tests/` | Tests for the shared code and data rules. |
| `data/raw/` | Downloaded source files. Git ignores this folder. |
| `data/processed/` | Daily sensor and weather tables. Git ignores this folder. |
| `reports/` | Completeness report, charts, and report outlines. |
| `docs/` | Project notes, including the leakage audit. |
| `app/` | Planned Streamlit app. The app is not yet implemented. |
| `models/` | Saved models. Git ignores this folder. |

## Important project rules

- Use `src/config.py` for shared paths, the random seed, the PM2.5 threshold, and data settings.
- Keep raw files unchanged. Do all cleaning in code.
- Use a time-based train/test split.
- Fit preprocessing on training data only.
- Do not use future information in model inputs.
- Cite the notebook or script that produced each figure.
- Write submitted reports and personal statements in the student's own words. Add the required AI-use declaration to each course deliverable.
- Keep API keys in `.env`. Never commit keys or personal files.

See [TASKS.md](TASKS.md) for team roles and presentation assignments.
