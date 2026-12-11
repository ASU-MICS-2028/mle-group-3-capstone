# AirWatch Accra

AirWatch Accra is a student project for predicting unhealthy air in Greater Accra.
The model predicts whether a sensor site's PM2.5 average will be above **35 µg/m³ tomorrow**.
A school leader or district health officer could use a warning to move outdoor activities indoors.

**Course:** ICS553 Machine Learning Essentials, Ashesi University, Fall 2026 (Final Capstone Project)
**Group 3:** Eric Elikplim Sunu (Problem lead) · Clifford Yeboah (Data lead) · Mubarak Tijani (Modelling lead) · Kobina (Ethics & documentation lead)
**Status:** see the [Roadmap issue](https://github.com/ASU-MICS-2028/mle-group-3-capstone/issues/35) for every task, owner and deadline.

This README is a handoff guide for teammates and new contributors. It explains the goal, the data,
the code, the current state, and the next work.

## Start here

1. Read the [working rules](#working-rules).
2. Read the roles and review rules in [TASKS.md](TASKS.md).
3. Read [data/README.md](data/README.md) before changing the data pipeline.
4. Use [Reproduce end to end](#reproduce-end-to-end) to rebuild everything with one command.
5. Check [docs/leakage_check.md](docs/leakage_check.md) before adding model features.

## Project goal

The model will make one binary prediction for each sensor site and date:

- `1` means tomorrow's 24-hour PM2.5 mean is above 35 µg/m³.
- `0` means tomorrow's 24-hour PM2.5 mean is 35 µg/m³ or lower.

The user is a school leader or district environmental health officer making an evening decision.
A missed unhealthy day is the most serious mistake. The team plans to prioritise recall while keeping precision useful.

**Recall** measures how many unhealthy days the model catches. **Precision** measures how many of its warnings are correct.

## Project status

Every part of the pipeline is in `main`: download and cleaning, labels and the season split,
decision-time features, five models against the naive rule, rolling validation, the final model
scored on the 2025/26 test season (more than once in the end; every later look is labelled), diagnostics, two derivations, the fairness review, the
website (the deployed artefact, https://asu-mics-2028.github.io/mle-group-3-capstone/) and the
Streamlit app (a local tool that runs the model for any evening). The [Roadmap (#35)](https://github.com/ASU-MICS-2028/mle-group-3-capstone/issues/35)
tracks what is left.

To rebuild everything, see [Reproduce end to end](#reproduce-end-to-end).

## How the pieces fit together

Who hands what to whom. Numbers are GitHub issues; the [Roadmap (#35)](https://github.com/ASU-MICS-2028/mle-group-3-capstone/issues/35) lists all 34, and the team board has an interactive map of every task.

**Critical path** (any delay here delays everything): #1 → #2 → #8 → #9 → #11 → #12 → #13 → #28.

```mermaid
flowchart TB
  subgraph E["Eric · Problem lead"]
    P1["Decision, threshold,<br/>cut-off time (#23)"]
    P2["Cost matrix +<br/>recall target (#24)"]
    APP["App + user guide<br/>(#27 #28 #29)"]
  end
  subgraph C["Clifford · Data lead"]
    D1["Download + check<br/>(#1)"] --> D2["Clean → daily_pm25.csv<br/>(#2)"]
    D3["Weather (#3)"]
  end
  subgraph M["Mubarak · Modelling lead"]
    M1["Label + time split<br/>(#8)"] --> M4["Baselines + 5 models<br/>(#9 #10 #11)"] --> M5["Validation (#12)"] --> M6["Final model<br/>+ threshold (#13)"]
  end
  subgraph K["Kobina · Ethics & docs lead"]
    E1["Datasheet,<br/>coverage (#16 #17)"]
    E3["Fairness by site,<br/>model card (#18 #21)"]
  end
  R["Everyone: report, slides,<br/>final review (#31–#34)"]
  P1 -- "cut-off time" --> D2
  D2 -- "daily_pm25.csv" --> M1
  D3 -- "weather" --> M4
  P2 -- "recall target" --> M6
  M6 -- "final_model.joblib" --> APP
  D1 -- "data facts" --> E1
  M5 -- "results per site" --> E3
  APP --> R
  E3 --> R
  M6 --> R
  classDef eric stroke:#0d7d8c,stroke-width:2px
  classDef cliff stroke:#a86a12,stroke-width:2px
  classDef mub stroke:#6447d1,stroke-width:2px
  classDef kob stroke:#bb3c66,stroke-width:2px
  class P1,P2,APP eric
  class D1,D2,D3 cliff
  class M1,M4,M5,M6 mub
  class E1,E3 kob
```

## Team and ownership

| Role | Owner | Main responsibility | Reviews |
|---|---|---|---|
| Problem lead | Eric | Define the decision, user, error costs, and app. | Ethics and documentation work. |
| Data lead | Clifford | Download, clean, and check the data. Review model features for leakage. | Modelling work. |
| Modelling lead | Mubarak | Build features, models, time-based validation, metrics, and the saved model. | Data work. |
| Ethics and documentation lead | Kobina | Datasheet, model card, fairness work, regulation, and report assembly. | Problem work. |

The issue board is the live checklist. [TASKS.md](TASKS.md) records the project roles and presentation assignments.
Do not mark a task done until its named reviewer approves the pull request.

## Dataset

### Air quality

The primary source is the [sensors.AFRICA Accra Air Quality Archive](https://open.africa/dataset/sensorsafrica-airquality-archive-accra).
It contains readings from low-cost sensors. Its value codes are `P2` for PM2.5, `P1` for PM10, and `P0` for PM1.
The dataset is listed as Creative Commons Attribution. See [data/README.md](data/README.md) for source and licence notes.

The default period is **September 2023 through October 2026**. April–September 2025 files are empty or near-empty and are skipped, which leaves three Harmattan seasons (2023/24, 2024/25, 2025/26): enough to train on one season, tune on the next and test on a season the model has never seen.
Use `--start-month` and `--end-month` to select a different period.

The current [coverage report](reports/data_completeness.csv) has 347 sensor-month rows over 37 months.
Of the main sensors, 4831 and 4833 have PM2.5 readings in all 37 months, 4829 in 36 and 4827 in 33.
Sensor 4847 has much less usable data.
These are measurements from the selected period, not a claim that every day is complete.
Run the assessment script after downloading data to regenerate the report.

### Weather

Weather comes from the [Open-Meteo historical weather archive](https://open-meteo.com/en/docs/historical-weather-api).
The script uses the Accra coordinates in `src/config.py` and the `Africa/Accra` timezone.
It does not need an API key.

The weather output columns are `date`, `temperature_mean_c`, `relative_humidity_mean_pct`, `precipitation_mm`,
`wind_speed_mean_kmh`, and `wind_direction_dominant_deg`.

### Data files and columns

| File | Columns or contents |
|---|---|
| `data/raw/YYYY-MM_sensor_data_archive.csv` | Original monthly files. The importer uses `sensor_id`, `location`, `lat`, `lon`, `timestamp`, `value_type`, and `value`. |
| `reports/data_completeness.csv` | Month, sensor ID, file size, row counts, date range, days with P2, and day coverage. |
| `data/processed/daily_pm25.csv` | `site`, `date`, `pm25_mean`, then `n_readings`, `n_hours`, `n_hours_to_cutoff`, the decision-time columns `pm25_to_cutoff`, `pm25_last6h`, `pm25_peak_hour`, and `n_sensors`. By default `site` is a position name such as `5.651_-0.186` (co-located sensors averaged); with `--no-merge-colocated` it is the sensor id. |
| `data/processed/exogenous_daily.csv` | Per site and day: CAMS PM2.5/dust/AOD and ERA5 humidity, temperature, dew point, rain and wind, averaged over hours before the decision hour. |
| `data/processed/sites.csv` | One row per PM2.5 sensor: `site`, `location`, `lat`, `lon`, `colocation_group`. |
| `data/processed/weather_daily.csv` | One row per Accra date, with the weather columns listed above. |

The raw archive files are large (about 2 GB) and are not committed. The processed files are committed.
Download them with the scripts below. The completeness report and generated charts are tracked in Git.

### Cleaning rules

The data code keeps `P2` readings only. It converts timestamps to Accra time before making daily dates.
It drops missing, non-numeric, non-finite, and negative PM2.5 values.
Readings above 500 µg/m³ (`config.PM25_MAX_VALID`, the top of the sensor's range) are dropped as implausible.

The current daily coverage rule requires readings in **18 distinct local hours**.
That is 75% of the day. It is a provisional rule and needs team approval.
The code keeps days below the rule, but leaves their `pm25_mean` empty.
The `n_readings` and `n_hours` columns help explain why a day was kept or blanked.

## Machine learning process

The deployed model is classical (logistic regression). A small neural network was tried for comparison only, and did not do better (`reports/experiments/README.md`, round 3).

1. **Download.** Get the monthly Accra sensor files.
2. **Check coverage.** Count rows and observed days for each sensor and month.
3. **Clean.** Keep valid P2 values and make daily site averages in Accra time.
4. **Get weather.** Download daily weather for the same dates.
5. **Join features.** Join weather and sensor data by date (`src/features.py`).
6. **Make the target.** Set the target to 1 when tomorrow's 24-hour mean is above 35 µg/m³. Otherwise set it to 0.
7. **Choose safe inputs.** Use only information available when the evening prediction is made.
8. **Split by time.** Train on earlier dates and test on later dates. Do not shuffle dates at random.
9. **Fit preprocessing on training data only.** Use scikit-learn Pipelines for imputers and scalers.
10. **Compare models.** Compare a “tomorrow is like today” baseline with logistic regression, a decision tree, a random forest, gradient boosting, and an SVM.
11. **Check errors.** Report recall and precision. Pay special attention to missed unhealthy days.
12. **Save and explain.** Save the selected model and connect it to the Streamlit app. Explain its limits in plain language.

The decision time is **18:00 on day D** (`config.DECISION_HOUR`, agreed in #23).
Features for day D use readings before 18:00 (`pm25_to_cutoff`, `pm25_last6h`, `pm25_peak_hour`)
and full days up to D−1. The full-day values of day D, and `weather_daily.csv`, include readings
from later that night, so they are never model inputs.
See [docs/leakage_check.md](docs/leakage_check.md).

## Set up the project

Use **Python 3.12 or newer** (the pinned numpy 2.5.5 needs it; the GitHub test check runs 3.12).
Create a virtual environment from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

On Windows PowerShell, activate the environment with:

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

You need an internet connection to download the public air quality and weather data.
The current pipeline does not need an API key.

## Reproduce end to end

With the environment active, from the repository root:

```bash
bash scripts/run_all.sh
```

It runs every step in this README in order and stops at the first error: the data scripts
(skipped when `data/processed/daily_pm25.csv` already exists, which it does: the built data files
and the saved model are committed), the EDA charts, the season split,
notebooks 01 to 04 (EDA, baselines, five models, rolling validation), the final model and its
test score, diagnostics (notebook 06), the derivation checks, the fairness review with
its mitigation, and the tests. Then start the app with `streamlit run app/app.py`.

**To rebuild the data from the raw files** (optional): delete `data/processed/daily_pm25.csv`
and run `run_all.sh` again. **If the download stops with `403 Forbidden`:** since 1 Dec 2026
openAFRICA puts a browser check in front of every file. Open the
[dataset page](https://open.africa/dataset/sensorsafrica-airquality-archive-accra) in a browser,
download each monthly file from September 2023 to October 2026, and save it as
`data/raw/YYYY-MM_sensor_data_archive.csv` (for example `data/raw/2023-09_sensor_data_archive.csv`).
Keep empty months (July 2025 is 0 bytes); the scripts skip them. The downloader skips files that
already exist, so `run_all.sh` then carries on.

## Website

`site/` is a static website (plain HTML, CSS and JavaScript, no build step), live at
https://asu-mics-2028.github.io/mle-group-3-capstone/. It has two parts:

- **Live** (`index.html`): the latest PM2.5 at 15 Breathe Accra sensors from the OpenAQ API, and
  the saved model's forecast at each for the most recent evening with at least 6 hours of
  readings before 18:00 (round 2's adopted rule C1, #63). `src/live.py` builds
  `site/data/live.json`; it needs `OPENAQ_API_KEY` in `.env` (free key from explore.openaq.org).
  The model learnt from our two sensors.AFRICA sensors and was checked unchanged at these sites
  in #62 (`reports/breathe_accra/`).
- **Replay** (`replay.html`), track record and how it works: the saved model's forecast for every
  evening of the test season, with what happened next.

```bash
python -m src.site_data                      # rebuild site/data/forecasts.json from the saved model
python -m src.live                           # live readings and forecasts (needs OPENAQ_API_KEY)
python -m http.server 8765 --bind 127.0.0.1  # then open http://127.0.0.1:8765/site/
```

`tests/test_site.py` checks that the site's numbers match `reports/test_predictions.csv` and
`reports/results_final.csv`, that each evening matches `src/predict.py`, and that later days
cannot change an evening's forecast. `tests/test_live.py` checks the live build on a fake feed:
coverage rules, falling back to the last good evening, and that readings after 18:00 cannot change
a forecast. `.github/workflows/pages.yml` rebuilds the live data and publishes `site/` every 3 hours
and when `main` changes it; it reads the key from the repository secret `OPENAQ_API_KEY`.

## Run the data pipeline step by step

Run these commands from the repository root:

```bash
python scripts/download_data.py
python scripts/assess_data.py
python scripts/build_data.py
python scripts/download_exogenous.py
python scripts/download_weather.py
python scripts/create_eda_figures.py
```

The downloader defaults to September 2023 through October 2026 (about 2 GB; empty archive months are skipped).
To choose a period, use `YYYY-MM` values:

```bash
python scripts/download_data.py --start-month 2023-09 --end-month 2024-08
```

Add `--force` to download those files again.
The daily builder accepts `--min-hours` if the team approves a different coverage rule, and
`--no-merge-colocated` to keep sensors that share a position apart (they are averaged by default).

The scripts make these outputs:

1. `scripts/download_data.py` saves unchanged monthly files under `data/raw/`.
2. `scripts/assess_data.py` writes `reports/data_completeness.csv`.
3. `scripts/build_data.py` writes `data/processed/daily_pm25.csv` and `data/processed/sites.csv`.
4. `scripts/download_exogenous.py` writes `data/processed/exogenous_daily.csv` (CAMS and ERA5, decision-time only). Use this for model features.
5. `scripts/download_weather.py` writes `data/processed/weather_daily.csv` (full-day values; for EDA only, not features).
6. `scripts/create_eda_figures.py` writes charts under `reports/figures/`.

`scripts/run_all.sh` runs these and every modelling step in one go.

## Explore the data

Run the notebook from the repository root:

```bash
jupyter notebook notebooks/01_eda.ipynb
```

The notebook calls shared functions in `src/eda.py`.
It makes six charts: missing days, PM2.5 distribution, days above the threshold by site, monthly threshold share,
Harmattan compared with other months, and adjacent-day PM2.5 values.
The charts describe the data. They do not show model performance.
Each saved chart names the notebook and data file that produced it.

The findings section is left for a student to write after reviewing the charts.

## Labels and time-based splits

```bash
python scripts/make_splits.py
```

- **Label** (`src/labels.py`): 1 when the site's mean PM2.5 on the next day is above
  35 µg/m³. Days are matched by date + 1, never by shifting rows, so a missing day
  gives no label instead of a wrong one.
- **Season split** (`src/validation.py`): train on 2023/24, choose settings and the warning
  threshold on rolling folds from March 2024 to March 2025, test once on 2025/26 (`config.VALIDATION_START`, `config.TEST_START`).
  All sites share the cut-off dates, and the last training day before each boundary is
  dropped because its label falls in the next season.
- **Rolling folds** for tuning: expanding window, 3-month blocks inside 2023/24 + 2024/25,
  same purge; blocks with fewer than 10 unhealthy days are skipped.
- The script writes `reports/split_summary.csv` and `reports/rolling_folds.csv`.

## Features

`src/features.py` (`make_features(daily, weather)`) builds 23 inputs per site-day from what
is known at 18:00 on day D: today's PM2.5 so far, the last 6 hours and the hourly peak;
yesterday's mean; 3- and 7-day means; unhealthy days in the past week; calendar terms
(cyclical month, Harmattan month); and CAMS dust/PM2.5/AOD, humidity, temperature, dew
point, rain and wind from `exogenous_daily.csv`, plus day-on-day changes in humidity and
dust. Lags use a complete calendar, so "yesterday" is always the previous calendar day.
The full list is `FEATURE_COLUMNS`.

## Baselines and model comparison

Run notebooks with the project environment **activated** (`source .venv/bin/activate`), so
`jupyter` and the kernel use the pinned packages in `requirements.txt` and not another Python
on your machine (for example Anaconda's): results and the saved model depend on the
scikit-learn version.

```bash
PYTHONPATH="$PWD" jupyter nbconvert --to notebook --execute --inplace notebooks/02_baselines.ipynb
PYTHONPATH="$PWD" jupyter nbconvert --to notebook --execute --inplace notebooks/03_models.ipynb
```

Models are fitted on 2023/24 and compared on 2024/25; the test season is kept for M6.
Logic lives in `src/models.py` (the line-up), `src/evaluate.py` (metrics, including skill
over the naive rule, onset/clearing results and week-block bootstrap intervals) and
`src/experiment.py` (fit, score, compare). Outputs: `reports/results_baselines.csv`,
`reports/results_models.csv`, `reports/results_models_ci.csv`, `reports/results_feature_sets.csv`.

## Rolling-origin validation and tuning

```bash
PYTHONPATH="$PWD" jupyter nbconvert --to notebook --execute --inplace notebooks/04_validation.ipynb
```

Each month from March 2024 to the end of the validation season is predicted by a model
trained only on earlier data; all months' predictions are pooled and scored. 80 candidates
(5 model families × small grids × class weighting × 2 feature sets) in `src/tuning.py`.
Outputs: `reports/results_cv.csv`, `reports/results_cv_selected.csv` and
`reports/selected_model.json` (the model carried into M6).

## Final model and test-season results

```bash
python scripts/train_final.py          # or run notebooks/05_final.ipynb
```

Chooses the warning threshold on the validation folds to reach `config.RECALL_TARGET`
(0.80, provisional until P2), refits the selected model on 2023/24 + 2024/25, scores the
test season once, and saves `models/final_model.joblib` + `models/final_model.json` (read by
`src/predict.py`). Outputs: `reports/results_final.csv`, `reports/results_final_ci.csv`,
`reports/test_predictions.csv`, `reports/final_threshold.json`,
`reports/final_model_coefficients.csv`.

## Diagnostics

```bash
PYTHONPATH="$PWD" jupyter nbconvert --to notebook --execute --inplace notebooks/06_diagnostics.ipynb
```

Six charts in `reports/figures/m7_*.png` (precision–recall with the threshold, confusion
matrices, calibration, permutation importance, errors by month, and a timeline of tomorrow's
air vs the model's chance), from `src/diagnostics.py`. Needs `scripts/train_final.py` first.

## Derivations (report Methods, LO3)

```bash
python scripts/check_derivations.py
```

Checks the two derivations in `reports/methods_derivations.md` against scikit-learn on the
final model's fitting rows: the hand-derived logistic-regression gradient is ~0 at the fitted
weights, and an exhaustive Gini search picks the same root split as scikit-learn's tree.
Writes `reports/derivation_checks.json`. The formulas are in `src/derivations.py`.

## Run tests

```bash
python -m pytest -q
```

Tests cover the data pipeline, the features and their leakage checks, the season split, the models and tuning, the final model, predictions for the app, the fairness review, the derivations and the report build (`tests/`).

## Project layout

| Path | Purpose |
|---|---|
| `src/config.py` | Shared paths, timezone, threshold, coverage setting, and source locations. |
| `src/data.py` | Reads raw P2 data and builds daily sensor tables. |
| `src/weather.py` | Downloads and shapes daily Open-Meteo weather. |
| `src/eda.py` | Loads the daily table and makes EDA figures. |
| `scripts/` | Command-line data and figure workflows. |
| `notebooks/` | Numbered notebooks that import reusable code from `src/`. |
| `tests/` | Automated tests for shared project code. |
| `data/raw/` | Original downloaded sensor files. Git ignores this folder. |
| `data/processed/` | Daily sensor and weather files (committed, about 4 MB). |
| `docs/` | Project documentation, including the leakage audit. |
| `reports/` | The report (`reports/report/`), slides, contribution statements, results tables and figures. |
| `app/` | The Streamlit app, a local tool that runs `src/predict.py` for any evening: `streamlit run app/app.py`. |
| `site/` | The deployed artefact: a static website built from the saved model by `src/site_data.py`. |
| `models/` | The saved final model and its settings (committed); other files are ignored. |

## Status and future work

The repository, report, ethics pack, website and slides are complete. The technical report is
[`reports/report/AirWatch_Accra_technical_report.pdf`](reports/report/AirWatch_Accra_technical_report.pdf)
(LaTeX source in [`reports/report/`](reports/report/)). The presentation slides are
[`reports/presentation/AirWatch_Accra_talk.pptx`](reports/presentation/AirWatch_Accra_talk.pptx). Each member's contribution
statement is in [`reports/contributions/`](reports/contributions/). Future work, as in the report's
conclusion:

- Talk to school heads and district health officers. We did not consult a user, so the 18:00
  timing, the advice wording and the recall target of 0.80 are the team's judgement.
- Compare our sensors with the reference monitor at the US Embassy in Accra and apply a local
  correction.
- Test tomorrow's weather forecasts as inputs for bad days that give no sign the evening before.
- Re-test the per-site warning lines on the 2026/27 Harmattan.

## Working rules

- Put reusable code in `src/`. Notebooks should import it instead of copying it.
- Keep raw data unchanged. Do all cleaning in code.
- Keep API keys in `.env`. Never commit keys or personal files.
- Use a time-based split. Never split dates at random.
- Fit preprocessing on training data only.
- Do not use information that would arrive after the prediction cutoff.
- Use classical models for the deployed forecast, compared against the naive "tomorrow = today" rule. Anything else (such as the small neural network) is a registered comparison only.
- Never invent numbers or references. Cite the notebook or script that produced every figure.
- Use British spelling in documentation.
- The team reviews and owns all submitted writing.
- Note any AI help so the team's AI-use declaration (below, and in the report) stays accurate.
- Work on an area branch and open a pull request. Wait for the named reviewer before merging.

## Useful links

- [Project task split](TASKS.md)
- [Data sources and data rules](data/README.md)
- [Leakage audit](docs/leakage_check.md)
- [Technical report (PDF)](reports/report/AirWatch_Accra_technical_report.pdf)
- [Presentation slides](reports/presentation/AirWatch_Accra_talk.pptx)
- [Contribution statements](reports/contributions/)
- [sensors.AFRICA Accra archive](https://open.africa/dataset/sensorsafrica-airquality-archive-accra)
- [Open-Meteo historical weather API](https://open-meteo.com/en/docs/historical-weather-api)

## AI-use declaration

Declared under the course AI policy (project brief, section 9). We used AI assistants (Claude and Claude Code from Anthropic,
and Google Gemini) to scaffold the repository, to draft and debug the code in `src/`, `scripts/`,
the notebooks, the tests, the Streamlit app and the website, to draft document skeletons, to check
quoted figures against the repository, and to draft the text of the report, the documents and the
slides from our results files and notes. The team reviewed, corrected and edited every part, and
all design decisions, analysis and writing are owned by the team.

- Every number in the documents is traced to the notebook, script or results file that produced
  it; `src/report_check.py` checks the report's numbers against their sources.
- No private or personal data were uploaded to any AI tool. The sensor and weather data are public
  open data.
