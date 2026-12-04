# Fairness review — AirWatch Accra (E2, E3, E4)

Owner: Kobina (Ethics & documentation lead) · Reviewer: Eric · Numbers checked by: Mubarak ·
Issues: #17 (§1), #18 (§2), #19 (§3) · Status: **draft skeleton**

> Every number below comes from a file in `reports/`, made by the script named next to it.
> Re-run `python scripts/make_fairness.py` after the final model changes and update the numbers.
> Every `[YOUR WORDS: …]` is analysis Kobina must write in his own voice. **Note on wording:** we
> have two places, so these are results *by site*; they are not results by group of people.

## 1. Who is missing? Sensor coverage across Accra (E2, #17)

**Where the sensors are.** All PM2.5 sensor ids with data, their months and their positions are in `reports/sensor_coverage.csv` (`scripts/make_fairness.py`, from
`reports/data_completeness.csv`).

| What we found | Evidence |
|---|---|
| The model covers **two positions**: `5.651_-0.186` (1 to 6 co-located sensors reporting on a given day, merged) and `5.568_-0.206` (sensor 4833) | `reports/test_predictions.csv`; `config.MERGE_COLOCATED_SENSORS` |
| The two positions are **9.5 km** apart | `scripts/make_fairness.py` (haversine distance between the site names) |
| A third position, `5.551_-0.200` (sensor 4847, about 2 km from 4833), ran Feb 2024 – Jan 2025 but has too few labelled days to model | `config.MIN_SITE_LABELLED_DAYS`; `reports/sensor_coverage.csv` |
| Every extra sensor id was placed **at the same position**, 5.651_-0.186: eight (4906–4920, even ids) during the 2024/25 Harmattan and four (4947, 4948, 4950, 4951) in Dec 2025 – Jan 2026. So in three years the archive never covered more than three known places (sensor 4946, with PM2.5 on 2 days, has no position) | Figure 1; `reports/sensor_coverage.csv`; `data/processed/sites.csv` |
| April–September 2025 has almost no data at any sensor | Figure 1 |

![Sensor coverage by month](../reports/figures/fairness_sensor_coverage.png)
*Figure 1. Share of days with any PM2.5 reading, by sensor and month. Source:
`reports/data_completeness.csv`; figure by `scripts/make_fairness.py`.*

![Modelled sensor positions](../reports/figures/fairness_sensor_positions.png)
*Figure 2. The two modelled positions with a 2 km "nearby" ring (`config.COVERAGE_RADIUS_KM`); grey
crosses are other sensor ids (`data/processed/sites.csv`). Figure by `scripts/make_fairness.py`.*

**To do (Kobina or Clifford):** name the neighbourhood each of the three positions is in, using a map
(paste the coordinates into any map app).

**Why a 2 km ring.** It is an assumption for the picture, not a measured footprint; PM2.5 can vary
between neighbourhoods a few kilometres apart (Alli et al., 2021, in `reports/report/references.bib`).
[YOUR WORDS: justify the radius you choose, or change `config.COVERAGE_RADIUS_KM` and re-run.]

**Who gets no warning.** [YOUR WORDS: 4–6 sentences. Which kinds of areas have no sensor (e.g.
peri-urban districts, the west and east of the metro area, markets, roadside schools), why a
school there gets no usable warning, and why the app must not let them pick the "nearest"
sensor 15 km away without saying so. Use the EPA's own network figures from
`docs/regulatory.md` §3.1 for context.]

## 2. Results by site and season, and one mitigation (E3, #18)

### 2.1 Disaggregated results (test season 2025/26)

Full table: `reports/fairness_by_site.csv` (`scripts/make_fairness.py`, from
`reports/test_predictions.csv` written by `notebooks/05_final.ipynb` / `scripts/train_final.py`).
Recall interval: 95% Wilson interval on the unhealthy days in that group. It treats days as
independent, but bad days cluster (31 of the 48 fall in January 2026), so it is too narrow: the
week-block bootstrap in `reports/results_final_ci.csv` gives 0.32–0.78 for the overall recall.

| Group | Rows | Unhealthy days | Final model: caught (recall, 95% CI) | Precision | Naive rule: caught (recall) |
|---|---|---|---|---|---|
| All | 480 | 48 | 29 (0.60, 0.46–0.73) | 0.74 | 31 (0.65) |
| Site 5.651_-0.186 | 212 | 39 | 29 (0.74, 0.59–0.85) | 0.78 | 29 (0.74) |
| **Site 5.568_-0.206** | 268 | **9** | **0 (0.00, 0.00–0.30)** | 0.00 (2 false alarms) | 2 (0.22) |
| Harmattan months (Nov–Feb) | 162 | 44 | 29 (0.66, 0.51–0.78) | 0.78 | 31 (0.70) |
| Other months | 318 | 4 | 0 (0.00, 0.00–0.49) | 0.00 | 0 (0.00) |
| Site 5.568_-0.206, Harmattan | 66 | 6 | 0 (0.00, 0.00–0.39) | 0.00 | 2 (0.33) |
| Site 5.651_-0.186, Harmattan | 96 | 38 | 29 (0.76, 0.61–0.87) | 0.83 | 29 (0.76) |

**Bad days with no prediction.** The table counts only days with a reading before 18:00 on day D.
The test season had 52 labelled bad days (`reports/split_summary.csv`); 4 had no such reading, so
no warning was possible: 3 of 12 at 5.568_-0.206 and 1 of 40 at 5.651_-0.186. Counting them as
missed, as a school would, the final model caught 29 of 52 (0.56) overall and **0 of 12** at
5.568_-0.206 (`recall_all_bad_days` and `unscored_positives` in `reports/fairness_by_site.csv`).

**Flags** (`config.FAIRNESS_MIN_POSITIVES` = 10, `config.FAIRNESS_RECALL_GAP` = 0.20):
- *Much worse recall:* site 5.568_-0.206 (0.00 vs 0.60 overall) and the non-Harmattan months.
- *Few unhealthy days:* every group except "all", site 5.651_-0.186, the Harmattan months and site 5.651_-0.186 in Harmattan. With 9
  unhealthy days the interval for site 5.568_-0.206 runs from 0 to 0.30, so the gap is real in
  direction but its size is uncertain.

**Per season.** The test set holds one season, so "by season" here means Harmattan vs other months.
Running `python scripts/make_fairness.py --mitigation` also writes the same table for the
**rolling folds from March 2024 to March 2025** (pooled, `split = "rolling folds Mar 2024 to Mar 2025"`;
they include the end of the 2023/24 training season), so
the site gap can be checked in a second season (results in §2.3).

**A data fact to explain, not hide.** In the training and validation seasons the shares of unhealthy next
days were 29% and 30% at 5.568_-0.206 and 25% and 41% at 5.651_-0.186, but in the
test season the share fell to **4%** at 5.568_-0.206 against 16% at 5.651_-0.186
(`reports/split_summary.csv`, `scripts/make_splits.py`).

Was 2025/26 really cleaner, or did a sensor change? Evidence from `reports/sensor_vs_cams.csv`
(`scripts/sensor_vs_cams.py`), which compares each site with the CAMS model at the same position:

| Harmattan months | 2023/24 | 2024/25 | 2025/26 |
|---|---|---|---|
| CAMS mean PM2.5 at 5.568_-0.206 (µg/m³) | 33.5 | 23.8 | 14.1 |
| Sensor mean at 5.568_-0.206 | 41.9 | 35.8 | 25.0 |
| Sensor mean at 5.651_-0.186 | 40.2 | 40.3 | 33.4 |
| Sensor ÷ CAMS at 5.568_-0.206 | 1.25 | 1.51 | 1.77 |
| Sensor ÷ CAMS at 5.651_-0.186 | 1.24 | 1.66 | 2.55 |

- CAMS, which does not depend on our sensors, puts the 2025/26 Harmattan at well under half the
  2023/24 level, so CAMS suggests the season was cleaner. But CAMS followed our sensors much less
  closely that season: correlation 0.48 at 5.568_-0.206 and 0.57 at 5.651_-0.186, against 0.89 and
  0.88 in 2023/24.
- The two sites read almost the same in 2023/24, but not in 2024/25: that Harmattan, 68% of days
  at 5.651_-0.186 were above 35, against 50% at 5.568_-0.206 (`share_above_threshold`). In 2025/26
  they split further: relative to CAMS, 5.651_-0.186 rose more than 5.568_-0.206.
- The split cannot have started with the sensors that joined 5.651_-0.186 in Dec 2025 (§1). On
  days with data at both sites, 5.651_-0.186 already read 27% higher than 5.568_-0.206 in October
  and November 2025. From Sep 2023 to Mar 2025 the monthly ratio stayed between 0.80 and 1.19
  (`data/processed/daily_pm25.csv`, checked 4 Dec). April to September 2025 has no data, and the
  gap first shows up right after it. The data cannot say which sensor is right; only a reference
  monitor could (`docs/datasheet.md` §3).
- CAMS is averaged over the hours before 18:00 (`src/exogenous.py`), but the sensor value is the
  full-day mean. Using the sensor's own hours before 18:00 instead changes each ratio above by 0.05
  or less (`ratio_same_hours` in the same file).
- **Ask Clifford:** did sensors.AFRICA record any repair, move or replacement at either position in
  2025?

[YOUR WORDS: what these numbers mean for a school near each site. Be concrete: "a school near
5.568_-0.206 would have received no warning on any of the 12 unhealthy days."]

### 2.2 Why the model misses at 5.568_-0.206

- The final model uses only the sensor's own PM2.5 history (`reports/final_model_coefficients.csv`);
  it has no site feature. So the same readings give the same chance at both sites.
- At 5.568_-0.206 the unhealthy days came in short bursts, with today's PM2.5 just below 35 on most
  of them (7 of 9 days below 35; `reports/test_predictions.csv`, column `pm25_today`). The model's
  chance on those 9 days ranged from 0.007 to 0.494, all under the shared threshold of 0.4995
  (`reports/final_threshold.json`).
- The site reads lower on average (mean `pm25_today` 17.8 vs 27.0 µg/m³ in the test season,
  `reports/test_predictions.csv`).
[YOUR WORDS: one paragraph pulling this together.]

### 2.3 Mitigation: a per-site warning threshold

**Proposal.** Keep the model, but give each site its own probability threshold, chosen on the
validation folds to reach the same recall target (`config.RECALL_TARGET`) at that site. A site with
fewer than `config.SITE_THRESHOLD_MIN_POSITIVES` (10) unhealthy validation days keeps the shared
threshold. Code: `src/fairness.py` (`site_thresholds`, `apply_site_thresholds`), tested in
`tests/test_fairness.py`. Suggested by Mubarak on #18.

**Rule fixed before the test season is used.** The thresholds come only from validation folds
(the same folds M6 used); they are applied once to `reports/test_predictions.csv`. This is still a
second look at the test season, so the report must call it a **post-hoc** check, not a new test score.

**Measured effect** (`python scripts/make_fairness.py --mitigation` on the committed data, 2 Dec 2026;
`reports/fairness_site_thresholds.csv`, `reports/fairness_by_site.csv`):

| Site | Threshold (shared → own) | Rolling-fold recall (shared → own) | Test: caught of scored bad days (shared → own) | Test false alarms (shared → own) |
|---|---|---|---|---|
| 5.568_-0.206 | 0.4995 → 0.405 | 0.75 → 0.81 | 0 of 9 → 2 of 9 | 2 → 4 |
| 5.651_-0.186 | 0.4995 → 0.590 | 0.84 → 0.81 | 29 of 39 → 28 of 39 | 8 → 7 |
| All | | 0.80 → 0.81 | 29 of 48 → 30 of 48 | 10 → 11 |

The rolling-fold recall with own thresholds is in-sample (the thresholds were chosen on those
folds), so only the test columns measure the effect. Two things stand out:
- In the rolling folds (Mar 2024 – Mar 2025) the model's recall at 5.568_-0.206 was **0.75**, not
  far below the other site. The gap is a 2025/26 problem, which fits the sensor split above.
- On the test season the fix moves 5.568_-0.206 from 0 to 2 of 9 caught, at the cost of 2 more
  false alarms there and 1 fewer catch at the other site. A small gain, on too few days to rule out
  chance.

A per-site threshold helps here only by accepting more false alarms at a site where unhealthy
days are rare. (An earlier draft listed test-season results at other thresholds; they were removed
on 4 Dec, because choosing a threshold from them would use the test season.) [YOUR WORDS: is that trade-off acceptable for the school-head user, given
that a missed day is the worst error (`CLAUDE.md`)?]

**Fallback if the threshold does not help.** Show a site-level reliability note in the app ("At
this sensor the model warned on 0 of 12 unhealthy days last season; also check the naive reading")
instead of a confident "Likely safe". [YOUR WORDS: which you recommend and why.]

## 3. Proxy analysis (E4, #19)

**Question.** Does any feature quietly stand in for something sensitive, such as how wealthy a
neighbourhood is, so that some people get fewer warnings for reasons unrelated to their air?

**What the model sees.** The final model (logistic regression, "PM2.5 history" feature set) uses
8 PM2.5 history features plus missing-value indicators (`reports/final_model_coefficients.csv`,
`reports/selected_model.json`). It has **no** site identity, coordinates, calendar or weather
features. The wider feature sets compared in M4/M5 add calendar, CAMS and weather drivers, but
none has a site id (`src/features.py`, `FEATURE_COLUMNS`).

**Where a proxy could still enter:**

| Path | Is it present? | Effect on who gets warned |
|---|---|---|
| Site id or location as a feature | No (above) | — |
| **Sensor placement**: which neighbourhoods have a sensor at all | Yes: two positions, placed by sensors.AFRICA hosts, not by need (§1) | Areas with no sensor get no warning. [YOUR WORDS: are hosts likely to be in better-off areas? Say what you know and what you don't; do not guess.] |
| **Sensor level**: one shared threshold on readings from sensors that read differently | Yes: 5.568_-0.206 reads lower (§2.2) | Fewer warnings at the lower-reading site, whatever its true air |
| **Missing data**: sensor faults and gaps | Yes, but evenly so far: 4829 and 4831 had long stuck periods (`data/README.md`) and the merged site has backups, yet in the test season each site lost 41 days with no reading before 18:00 (309 − 268 and 253 − 212: `reports/split_summary.csv` rows minus scored rows in `reports/test_predictions.csv`) | Those days get "No prediction" at either site; a single-sensor site is more exposed if its one sensor fails |
| Neighbourhood wealth directly | Not measured: we have no income data for the two positions | [YOUR WORDS] |

**Evidence from the literature.** Alli et al. (2021) measured PM2.5 at many sites across Accra and
found differences by land use (commercial and high-density residential areas higher than peri-urban
ones) (`reports/report/references.bib`, `alli2021accra`). [YOUR WORDS: what this implies: if
sensors sit mostly in one kind of area, the model learns that area's pattern.]

**Conclusion.** [YOUR WORDS: 3–4 sentences. With no site feature, the model itself does not use
location as a proxy; the fairness risk sits in where sensors are and how they read. Say what
the team does about it (coverage note in the app, per-site threshold, sensor check against the US
Embassy monitor in `docs/datasheet.md`).]

---

**AI-use declaration:** [YOUR WORDS, using the brief's format. Say that Claude Code wrote
`src/fairness.py`, `scripts/make_fairness.py`, the tests and this skeleton with the numbers
filled from `reports/`, and that Kobina checked the numbers and wrote every `[YOUR WORDS]`
section.]
