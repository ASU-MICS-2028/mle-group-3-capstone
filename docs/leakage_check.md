# Leakage audit — data lead draft

This audit records the data available in the current branch. It is not a model sign-off:
the problem lead has not yet committed the decision cutoff, and the modelling features are
not in this checkout. Review and update this table with the problem and modelling leads.

| Column or feature | Source | Latest moment represented | Verdict for next-day prediction |
|---|---|---|---|
| `site` | sensors.AFRICA `sensor_id` | Static sensor identifier | Safe as an identifier; check that it is not an unintended proxy. |
| `date` | P2 timestamp converted to `Africa/Accra` | Local calendar date | Safe as an index; do not let date-derived fields expose the future split. |
| `pm25_mean` | Valid P2 readings grouped by site and local date | End of that local day | **Blocked for day D** at an evening decision (it includes readings after prediction time). Safe for D−1 and earlier (lags, rolling means ending D−1). Used for the label of D+1. |
| `pm25_to_cutoff`, `pm25_last6h`, `pm25_peak_hour`, `n_hours_to_cutoff` | Same readings, hours starting before `config.DECISION_HOUR` (proposed 18:00) on day D | 17:59 on day D | **Safe at the proposed cut-off.** Tested: changing readings at or after 18:00 does not change them (`tests/test_data.py`). The naive baseline should use `pm25_to_cutoff`, not `pm25_mean`. |
| `n_readings`, `n_hours` | Counts of valid P2 observations by site and local date | End of that local day | **Blocked for same-day use** until the cutoff is set; may be used for data quality filtering. |
| Daily weather fields (`weather_daily.csv`) | Open-Meteo historical archive, `Africa/Accra` | End of the named local day | **Blocked for same-day use**: full-day values include hours after the cut-off. Use `exogenous_daily.csv` instead. |
| CAMS and ERA5 drivers (`exogenous_daily.csv`) | Open-Meteo air-quality (CAMS) and archive (ERA5), hourly at each sensor position | 17:59 on day D | **Safe at the proposed cut-off**: only hours before `DECISION_HOUR` are averaged (tested in `tests/test_exogenous.py`). Archived values for D+1 are **never** used: they are built after the fact, not the forecast a user saw on day D. Day-before forecasts (Open-Meteo previous-runs) only exist from about 2025, so they are left out to keep features identical across seasons. |
| Rolling means and lags | Modelling pipeline (not yet present) | Unknown | **Not audited:** modelling lead must show each window is shifted so it uses only observations available by the cutoff. |
| Target `pm25_next_day` / unhealthy label | Next local day's daily PM2.5 mean; threshold in project configuration | End of D+1 | Target only; must never appear in the feature matrix. |
| Train/test split and preprocessing | Modelling pipeline (not yet present) | Unknown | **Not audited:** confirm chronological split and fit imputers/scalers inside training-only pipelines. |
| Sensor fault checks (`qc_flag`) | Same readings | Full-day checks use the whole day; `_cutoff` checks use only hours before `DECISION_HOUR` | **Safe**: a fault after the cut-off cannot blank a decision-time value (tested in `tests/test_data.py`). The cross-site spike check compares like with like (full-day vs full-day, cut-off vs cut-off). |
| Co-located sensors (4827, 4829, 4831) | `data/processed/sites.csv` (same rounded coordinates, `colocation_group`) | Static | **Risk for any split by site:** these three read almost the same values (hourly correlation 0.996–0.999), so holding one out while training on the others leaks. A date split shared by all sites is safe. Either merge them (`config.MERGE_COLOCATED_SENSORS`, `--merge-colocated`) or keep them apart and report the effective sample size honestly. Team decision. |

## Required decisions and handoff

1. Problem lead: record the exact local prediction cutoff in `docs/problem_framing.md`. 18:00 is proposed (`config.DECISION_HOUR`) and the pipeline already supports it.
2. Modelling lead: map every feature to its source and latest observation time at that cutoff.
3. Data lead: revisit aggregation and filtering against that cutoff and record any changes here.
4. Modelling lead: confirm chronological train/test dates and training-only preprocessing.

Until these checks are resolved, full-day D measurements cannot be signed off for an
evening forecast of D+1. The cutoff and feature timing are not assumptions made by this draft.

AI-use declaration: **[YOUR WORDS: add the declaration required by the project brief.]**
