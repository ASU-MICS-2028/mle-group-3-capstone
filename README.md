# AirWatch Accra

Next-day unhealthy-air warnings for Accra neighbourhoods, built with classical machine learning.

**Course:** ICS553 Machine Learning Essentials, Ashesi University, Fall 2026 (Final Capstone Project)
**Group 3:** Eric Sunu (Problem lead) · Clifford (Data lead) · Mubarak (Modelling lead) · Kobina (Ethics & documentation lead)
**Status:** proposal approved; Week 10, starting data acquisition and problem framing.

## The problem in one sentence
Each evening, predict whether tomorrow's average PM2.5 at an Accra sensor site will go above
35 µg/m³ ("unhealthy for sensitive groups"), so a school head or district health officer can decide
whether to move outdoor activities indoors.

## Layout
| Path | What goes in it |
|---|---|
| `src/` | Reusable Python modules, one job each (`config.py`, then data loading, features, models, validation). |
| `notebooks/` | Numbered notebooks (`01_…`, `02_…`) that import from `src/` and run top to bottom. |
| `tests/` | Automatic checks for `src/` (run with `python -m pytest -q`). |
| `app/` | The Streamlit app people actually use. |
| `docs/` | Problem framing, datasheet, model card, app explainer. |
| `reports/` | Report, result tables (CSV) and `figures/`. |
| `scripts/` | Command-line helpers (download data, run everything). |
| `data/` | Not committed. `data/README.md` says where each file comes from. |
| `models/` | Not committed. Saved trained models. |

## Setup
```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q            # check everything works
```

## How to reproduce

The data pipeline is available now. It downloads the selected twelve-month Accra archive
range, writes a measured completeness table, builds the daily PM2.5 file, and retrieves
matching historical weather:

```bash
python -m pip install -r requirements.txt
python scripts/download_data.py
python scripts/assess_data.py
python scripts/build_data.py
python scripts/download_weather.py
python -m pytest -q
```

The default source period is September 2023–August 2024. See `data/README.md` for changing
the range and the provisional daily coverage rule. The modelling, evaluation, and app
stages depend on the M1–M6 work and are not yet present in this checkout; the full
end-to-end reproduction command will be added when those stages are available.

## Conventions
- Constants (paths, seed, the 35 µg/m³ threshold) come from `src/config.py`, never hard-coded.
- Split by time, never at random. Preprocessing is fitted on training data only.
- Work on a branch (`problem/…`, `data/…`, `modelling/…`, `ethics/…`) and open a pull request;
  the reviewer in `TASKS.md` approves it.
- Keep personal notes in `personal/` (ignored by Git).

## Who does what
See `TASKS.md`.
