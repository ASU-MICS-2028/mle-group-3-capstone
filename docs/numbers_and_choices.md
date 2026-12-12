# Why each number: sources and judgement calls

Every number the team chose, where it is set, and why. **Source** means the value comes from a
standard, a paper or a datasheet. **Judgement** means we picked it; the reason is written next to
it so a reader can disagree with it. **Derived** means the pipeline computed it from our data
under a rule fixed beforehand. Numbers that are *results* (recall, PR-AUC and so on) are not
listed here; each of those cites the file that produced it.

## The decision

| Value | Set in | Type | Why |
|---|---|---|---|
| **35 µg/m³** next-day 24-hour mean PM2.5 | `config.PM25_THRESHOLD` | Source | Ghana's own 24-hour limit (GS 1236:2019), which a Ghanaian school head or district officer would recognise. The US EPA's 2024 AQI also starts "Unhealthy for Sensitive Groups" at 35.5. Reasoning in `docs/problem_framing.md` §4. |
| 15 µg/m³ (shown, not used for the label) | `config.WHO_24H_GUIDELINE` | Source | WHO 2021 24-hour guideline. 87% of our site-days are above it (`data/processed/daily_pm25.csv`), so a label at 15 would warn almost every day and be ignored. |
| **18:00** decision time | `config.DECISION_HOUR` | Judgement (#23) | Late enough that most of the day's readings are in, early enough to tell staff and parents before the next morning. We did not ask a school head (`docs/problem_framing.md` §8); that is future work. |
| 1 day ahead | `config.HORIZON_DAYS` | Judgement | The school decision is about tomorrow's timetable. |
| **Recall 0.80** target | `config.RECALL_TARGET` | Judgement, with sources (#24) | No published standard fixes a recall level for air-quality warnings. The US EPA judges warning programmes by detection rate together with false alarms, and notes that frequent false alarms lead people to ignore warnings (EPA-456/R-03-002, 2003). A recent review reports a PM2.5 warning model in Seoul keeping detection at 80% while cutting false alarms (Xi and Chen, 2026). On our folds 0.80 is also what "tomorrow = today" reaches, so the model must at least match the free rule. Going from 0.80 to 0.90 on the folds cost about one extra false alarm per extra catch (`reports/experiments/d3_recall_targets.csv`). |
| Warning line **0.4995** | `models/final_model.json` | Derived | The highest probability cut-off at which recall reached 0.80 on the pooled validation-fold predictions (`reports/final_threshold.json`). Chosen before the test season was opened. |
| No precision floor | `docs/problem_framing.md` §6 | Judgement | A missed bad day is the worse error for a school. At recall 0.80 the folds gave precision 0.78, which we judged usable. |

## Data cleaning

| Value | Set in | Type | Why |
|---|---|---|---|
| **18 of 24 hours** for a valid day | `config.DAILY_MIN_HOURS` | Source | The US EPA's completeness rule for 24-hour PM2.5 averages: valid with at least 75% of hourly values (40 CFR Part 50, Appendix N). |
| Drop readings above **500 µg/m³** | `config.PM25_MAX_VALID` | Source | Top of the effective range in the Plantower PMS5003 datasheet. Every PM2.5 row in the archive is from a PMS5003 (`docs/datasheet.md` §3). |
| Stuck sensor: over **50%** zeros, or hourly std below **0.05** | `config.QC_MAX_ZERO_SHARE`, `QC_MIN_HOURLY_STD` | Judgement | Set after sensor 4831 read exactly 0.0 for most of April to August 2026. Real Accra air never reads zero for half a day, so the bar is loose enough to keep any real day. |
| Spike: over **4×** and **30 µg/m³** above the other position | `config.QC_SPIKE_RATIO`, `QC_SPIKE_MIN_DIFF` | Judgement | The two positions (about 9 km apart) rise together in Harmattan episodes, so a real episode does not trip it. Sensor 4831 read 145 to 339 in September 2026 while the other position and CAMS read about 15. Both conditions must hold, so a small reading that doubles is not flagged. |
| Co-located sensor off by more than **max(5 µg/m³, 30%)** of the group median | `config.COLOCATED_MAX_ABS_DEV`, `COLOCATED_MAX_REL_DEV` | Judgement | Sensors at one position correlate at 0.996 to 0.999 hourly, so a large gap means a faulty unit. The 5 µg/m³ floor stops clean-air days, where 30% is only a few µg/m³, from being flagged. |
| Merge co-located sensors | `config.MERGE_COLOCATED_SENSORS` | Judgement, from data (#35) | Same coordinates and near-identical readings: keeping them apart would count one place several times. |
| Sites need **100** labelled days | `config.MIN_SITE_LABELLED_DAYS` | Judgement | Removes sensor 4847, which has about 10. Too few to learn from or test on; both remaining sites have far more. |

## Validation and model choice

| Value | Set in | Type | Why |
|---|---|---|---|
| Seasons start **1 September** | `config.VALIDATION_START`, `TEST_START` | Judgement, from data | Each season then holds a whole Harmattan (November to February, Alli et al., 2021), so train, validation and test each see one. Splitting by time, never at random, is a course rule; Bergmeir and Benítez (2012) and Cerqueira et al. (2020) explain why. |
| **13** monthly folds, March 2024 to March 2025 | `src/tuning.py` (`FIRST_CV_MONTH`) | Judgement | The first fold trains on September 2023 to February 2024, so every fold has a full Harmattan to learn from. The folds stop at March 2025 because April to September 2025 has no data. |
| Folds with fewer than **10** bad days are skipped | `config.MIN_FOLD_POSITIVES` | Judgement | With under 10 bad days one miss moves recall by more than 10 points, so the fold says little. |
| **PR-AUC** as the main metric | `docs/experiment_protocol.md` | Source | Bad days are about 1 in 10 at test time; Saito and Rehmsmeier (2015) show PR curves are more informative than ROC curves when positives are rare. |
| Tie margin **0.005** PR-AUC | `src/tuning.select_final` | Judgement, from data | The 95% interval for the PR-AUC gap between our model and "tomorrow = today" runs from −0.023 to +0.040 (`reports/results_cv_selected.csv`), so gaps under 0.005 are noise. Among tied models the better probabilities (Brier skill, Brier 1950) win, then the simpler model, because the app shows a chance and the weights explain it. |
| Small grids (80 set-ups) | `src/tuning.py` | Judgement | 664 scored site-days with 166 bad ones. A big search would pick a winner by luck; every family already landed within about 0.01 PR-AUC of the naive rule. |
| Neural networks: **16** units, and 32 then 16 | `docs/experiment_protocol.md` round 3 | Judgement, fixed before running | One small and one slightly larger network, written down before any result, so the comparison could not be tuned after seeing scores. Five seeds averaged so one lucky start does not decide it. |
| Week blocks in the bootstrap | `src/evaluate.block_bootstrap_ci` | Source | Bad days come in runs, so single days are not independent. Resampling whole weeks keeps the runs together (Künsch, 1989). |
| **1000** bootstrap draws (4000 in the pre-registered experiments) | `src/evaluate.py`, `docs/experiment_protocol.md` | Judgement | Enough for stable 95% intervals; the experiments used more because they test several metrics at a stricter level (Bonferroni, 1 − 0.05 / 3K). |
| Seed **42** | `config.SEED` | Convention | Any fixed number works; fixing one makes every run give the same numbers. |

## Fairness and the website

| Value | Set in | Type | Why |
|---|---|---|---|
| A group is flagged at **0.20** below overall recall | `config.FAIRNESS_RECALL_GAP` | Judgement | Even at the north site, with 39 bad days in the test season, the recall interval runs from 0.59 to 0.85 (`reports/fairness_by_site.csv`), so smaller gaps cannot be told apart from noise. |
| A group needs **10** bad days to be compared | `config.FAIRNESS_MIN_POSITIVES`, `SITE_THRESHOLD_MIN_POSITIVES` | Judgement | Same reason as the fold rule: below 10, one day moves recall by over 10 points. |
| **2 km** "near a sensor" on the coverage map | `config.COVERAGE_RADIUS_KM` | Judgement | An assumption for illustration, not a measured footprint. `docs/fairness.md` §1 shows how the picture changes at other radii. |
| **5 km** "far from a sensor" warning on the website | `site/assets/app.js` (`FAR_KM`) | Judgement | Past this, the page warns that the user's air may differ from the sensor's. Not a measured range. |
| Live page refreshes every **3 hours**, including 18:20 | `.github/workflows/pages.yml` | Judgement | Frequent enough to stay current, and the 18:20 run publishes the forecast just after the 18:00 decision time. |
