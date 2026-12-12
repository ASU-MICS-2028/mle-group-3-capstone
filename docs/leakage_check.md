# Leakage audit

Every column and feature, the latest moment it represents, and whether the model may use it at
the 18:00 decision time (`config.DECISION_HOUR`, agreed in #23). Signed off by the Data and
Modelling leads; the tests named in each row fail if a feature starts to use later data.

| Column or feature | Source | Latest moment represented | Verdict for next-day prediction |
|---|---|---|---|
| `site` | sensors.AFRICA `sensor_id` | Static sensor identifier | Safe as an identifier; check that it is not an unintended proxy. |
| `date` | P2 timestamp converted to `Africa/Accra` | Local calendar date | Safe as an index; do not let date-derived fields expose the future split. |
| `pm25_mean` | Valid P2 readings grouped by site and local date | End of that local day | **Blocked for day D** at an evening decision (it includes readings after prediction time). Safe for D−1 and earlier (lags, rolling means ending D−1). Used for the label of D+1. |
| `pm25_to_cutoff`, `pm25_last6h`, `pm25_peak_hour`, `n_hours_to_cutoff` | Same readings, hours starting before `config.DECISION_HOUR` (18:00, confirmed in #23) on day D | 17:59 on day D | **Safe at the 18:00 cut-off.** Tested: changing readings at or after 18:00 does not change them (`tests/test_data.py`). The naive baseline should use `pm25_to_cutoff`, not `pm25_mean`. |
| `n_readings`, `n_hours` | Counts of valid P2 observations by site and local date | End of that local day | **Not a feature.** Used only to decide whether a day has enough readings (18 hours). |
| CAMS and ERA5 drivers (`exogenous_daily.csv`) | Open-Meteo air-quality (CAMS) and archive (ERA5), hourly at each sensor position | 17:59 on day D | **Safe at the 18:00 cut-off**: only hours before `DECISION_HOUR` are averaged (tested in `tests/test_exogenous.py`). Archived values for D+1 are **never** used: they are built after the fact, not the forecast a user saw on day D. Day-before forecasts (Open-Meteo previous-runs) only exist from about 2025, so they are left out to keep features identical across seasons. |
| Model features (`src/features.py`, M3) | `daily_pm25.csv` + `exogenous_daily.csv` | 17:59 on day D | **Safe at the 18:00 cut-off (modelling lead; for data-lead review).** "Today" = `pm25_to_cutoff`; `pm25_yesterday`, 3-/7-day means and `days_above_7d` use full days D−1 and earlier plus today-so-far; lags are taken on a complete daily calendar (a missing day gives an empty lag, never the previous row). Tests: changing anything dated after D, or day D's full-day mean, leaves day D's features unchanged (`tests/test_features.py`). If a caller passes only `pm25_mean` (the app), "today" falls back to the full-day mean, which is only valid after midnight. |
| Target `pm25_next_day` / unhealthy label | Next local day's daily PM2.5 mean; threshold in project configuration | End of D+1 | Target only; must never appear in the feature matrix. |
| Train/test split (`src/validation.py`, M1) | Labelled rows | — | **Safe:** split by season with shared cut-offs (train 2023/24, validation 2024/25, test 2025/26); rows whose label date crosses a boundary are purged (`tests/test_labels_validation.py`). Preprocessing (imputers, scalers) must sit inside the model Pipeline and be fitted on training rows only (M2/M4). |
| Sensor fault checks (`qc_flag`) | Same readings | Full-day checks use the whole day; `_cutoff` checks use only hours before `DECISION_HOUR` | **Safe**: a fault after the cut-off cannot blank a decision-time value (tested in `tests/test_data.py`). The cross-site spike check compares like with like (full-day vs full-day, cut-off vs cut-off). |
| Co-located sensors (4827, 4829, 4831) | `data/processed/sites.csv` (same rounded coordinates, `colocation_group`) | Static | **Risk for any split by site:** these three read almost the same values (hourly correlation 0.996–0.999), so holding one out while training on the others leaks. A date split shared by all sites is safe. **Decided: merged** into one site per position (`config.MERGE_COLOCATED_SENSORS = True`, #35). |

## Decisions this audit depended on

1. Decision time: 18:00 on day D (#23; `config.DECISION_HOUR`).
2. Every model feature is mapped to its source and latest time in the table above.
3. Aggregation and filtering use the same cut-off: decision-time columns only count hours before 18:00.
4. The split is by season with shared dates, and all preprocessing sits inside the model Pipeline,
   fitted on training rows only (`tests/test_labels_validation.py`).
