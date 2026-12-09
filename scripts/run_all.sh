#!/usr/bin/env bash
# Rebuild the whole project in README order, stopping at the first error (D6, #6).
# Run from the repository root with the project environment active:  bash scripts/run_all.sh
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH="$PWD"  # absolute: notebook kernels start inside notebooks/

if [ ! -f data/processed/daily_pm25.csv ]; then
  echo "== Data: download, check, clean, drivers, weather"
  python scripts/download_data.py      # 403? See README "Reproduce end to end".
  python scripts/assess_data.py
  python scripts/build_data.py
  python scripts/download_exogenous.py
  python scripts/download_weather.py
else
  echo "== Data: using the existing data/processed/ files"
fi

echo "== EDA charts"
python scripts/create_eda_figures.py

echo "== Labels and season split"
python scripts/make_splits.py

for nb in 01_eda 02_baselines 03_models 04_validation; do
  echo "== Notebook $nb"
  python -m jupyter nbconvert --to notebook --execute --inplace "notebooks/$nb.ipynb"
done

echo "== Final model, threshold and test score"
python scripts/train_final.py

echo "== Diagnostics, derivations, fairness"
python -m jupyter nbconvert --to notebook --execute --inplace notebooks/06_diagnostics.ipynb
python scripts/check_derivations.py
python scripts/make_fairness.py --mitigation
python scripts/sensor_vs_cams.py

echo "== Website data (site/data/forecasts.json)"
python -m src.site_data

echo "== Tests"
python -m pytest -q

echo "Done. Start the app with:  streamlit run app/app.py"
