# Leakage audit — data lead draft

This audit records the data available in the current branch. It is not a model sign-off:
the problem lead has not yet committed the decision cutoff, and the modelling features are
not in this checkout. Review and update this table with the problem and modelling leads.

| Column or feature | Source | Latest moment represented | Verdict for next-day prediction |
|---|---|---|---|
| `site` | sensors.AFRICA `sensor_id` | Static sensor identifier | Safe as an identifier; check that it is not an unintended proxy. |
| `date` | P2 timestamp converted to `Africa/Accra` | Local calendar date | Safe as an index; do not let date-derived fields expose the future split. |
| `pm25_mean` | Valid P2 readings grouped by site and local date | End of that local day | **Blocked:** if the decision is made before local midnight, the full-day mean includes readings after prediction time. |
| `n_readings`, `n_hours` | Counts of valid P2 observations by site and local date | End of that local day | **Blocked for same-day use** until the cutoff is set; may be used for data quality filtering. |
| Daily weather fields | Open-Meteo historical archive, `Africa/Accra` | End of the named local day | **Blocked for same-day use** until the cutoff is set; observed day D weather is future information at an evening cutoff before day D ends. |
| Rolling means and lags | Modelling pipeline (not yet present) | Unknown | **Not audited:** modelling lead must show each window is shifted so it uses only observations available by the cutoff. |
| Target `pm25_next_day` / unhealthy label | Next local day's daily PM2.5 mean; threshold in project configuration | End of D+1 | Target only; must never appear in the feature matrix. |
| Train/test split and preprocessing | Modelling pipeline (not yet present) | Unknown | **Not audited:** confirm chronological split and fit imputers/scalers inside training-only pipelines. |
| Co-located sensors (4827, 4829, 4831) | `data/processed/sites.csv` (same rounded coordinates, `colocation_group`) | Static | **Risk for any split by site:** these three read almost the same values (hourly correlation 0.996–0.999), so holding one out while training on the others leaks. A date split shared by all sites is safe. Either merge them (`config.MERGE_COLOCATED_SENSORS`, `--merge-colocated`) or keep them apart and report the effective sample size honestly. Team decision. |

## Required decisions and handoff

1. Problem lead: record the exact local prediction cutoff in `docs/problem_framing.md`.
2. Modelling lead: map every feature to its source and latest observation time at that cutoff.
3. Data lead: revisit aggregation and filtering against that cutoff and record any changes here.
4. Modelling lead: confirm chronological train/test dates and training-only preprocessing.

Until these checks are resolved, full-day D measurements cannot be signed off for an
evening forecast of D+1. The cutoff and feature timing are not assumptions made by this draft.

AI-use declaration: **[YOUR WORDS: add the declaration required by the project brief.]**
