# Data and pipeline — report section scaffold

This is a scaffold for Clifford's report section. The team report template from E7 was not
present in this checkout, so transfer this outline into that template before submission.

## Sources and study period

[YOUR WORDS: describe the sensors.AFRICA Accra archive and Open-Meteo source, the selected
September 2023–August 2024 period, and why it includes the full November–February Harmattan
season. Cite the sources in the format required by the report template.]

## Coverage and data quality

[YOUR WORDS: summarise the measured sensor-month coverage in `reports/data_completeness.csv`.
Explain which sensor IDs have usable P2 records, where there are gaps, and what the coverage
means for the analysis. The file was produced by `scripts/assess_data.py`.]

## Cleaning and aggregation

[YOUR WORDS: explain the P2-only filter, invalid-reading handling, Africa/Accra date conversion,
site-day aggregation, and the provisional 18-distinct-hour quality rule in `src/data.py`. State
the final rule only after it is agreed with the team and checked against the prediction cutoff.]

## Weather and leakage

[YOUR WORDS: describe the weather variables and units in `data/processed/weather_daily.csv`,
then explain the unresolved timing issue documented in `docs/leakage_check.md`. Do not claim
that full-day D values are safe for an evening prediction until the cutoff is confirmed.]

## Figures and generated evidence

[YOUR WORDS: refer to the appropriate charts under `reports/figures/` and the notebook that
generated them. Keep interpretation descriptive and distinguish data coverage from model
performance.]

AI-use declaration: **[YOUR WORDS: add the declaration required by the project brief.]**
