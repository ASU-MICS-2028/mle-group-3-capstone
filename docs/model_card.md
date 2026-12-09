# Model card — AirWatch Accra next-day warning (E6)

Owner: Kobina (Ethics & documentation lead) · Numbers confirmed by: Mubarak (Modelling lead) ·
Reviewer: Eric · Issue: #21 · Status: **draft skeleton**

> Follows the sections of Mitchell et al., "Model Cards for Model Reporting" (2019). Every number
> cites the file in `reports/` that holds it and the script or notebook that wrote it. If the final
> model changes (review of #44), re-run `scripts/train_final.py` and `scripts/make_fairness.py`
> and update the numbers here. Every `[YOUR WORDS: …]` must be written by Kobina.

## 1. Model details

| Item | Value | Source |
|---|---|---|
| Model | Logistic regression (scikit-learn Pipeline: median imputer with missing-value indicators, standard scaler, classifier), C = 0.1, no class weighting | `reports/selected_model.json`; `src/models.py` |
| Inputs | 8 features from the sensor's own PM2.5 history, all known at 18:00 on day D: `pm25_today`, `pm25_last6h`, `pm25_peak_hour`, `pm25_yesterday`, `pm25_change_1d`, `pm25_mean_3d`, `pm25_mean_7d`, `days_above_7d` | `reports/final_model_coefficients.csv`; `src/features.py` |
| Output | A chance (0–1) that tomorrow's 24-hour mean PM2.5 at the sensor is above 35 µg/m³, and a warning when the chance is at least **0.4995** | `reports/final_threshold.json`; `src/config.py` (`PM25_THRESHOLD`) |
| How the threshold was set | The highest threshold reaching recall 0.80 (`config.RECALL_TARGET`, **provisional** until P2, #24) on pooled validation-fold predictions (664 rows) | `reports/final_threshold.json`; `src/final.py` |
| Training data | All labelled site-days 2023-09-14 to 2025-03-17 (train + validation seasons), two sites | `src/final.py` (`run_final`); `reports/split_summary.csv` |
| Chosen how | 80 candidates (5 model families × settings × weighting × 2 feature sets) on monthly expanding-window folds; ties within 0.005 PR-AUC broken by Brier skill, then simplicity | `src/tuning.py`; `notebooks/04_validation.ipynb`; PR #43 |
| Developers | ICS553 Group 3, Ashesi University, Fall 2026. Modelling lead: Mubarak | `TASKS.md` |
| Version / date | `models/final_model.joblib` at commit `3b0e7d6`, 1 Dec 2026 | |
| Licence | None chosen by the team | |
| Contact | GitHub issues: https://github.com/ASU-MICS-2028/mle-group-3-capstone/issues | |

**Largest coefficients** (standardised inputs): `pm25_last6h` 0.97, `pm25_mean_7d` 0.76,
`pm25_today` 0.71, `pm25_mean_3d` 0.64, `pm25_yesterday` 0.63 (`reports/final_model_coefficients.csv`).
The model leans on the most recent hours and the past week.

## 2. Intended use

- **Primary user:** a school head or district environmental health officer in Accra, deciding each
  evening whether to move tomorrow's outdoor activities indoors or issue a warning (`CLAUDE.md`;
  `docs/problem_framing.md`, PR #37).
- **Primary use:** an advisory next-day warning for the area **near one of the two sensor sites**,
  shown in the Streamlit app (`app/app.py`, PR #37) with its chance and the last 14 days of readings.
- Teachers and school heads just need a simple yes or no answer on whether to move PE indoors
  tomorrow. We still show the percentage chance next to it so they can see how close it was to the
  cutoff.

## 3. Out-of-scope uses

- An official air-quality alert, or evidence that the national standard (GS 1236:2019) was breached:
  the readings are from uncorrected low-cost sensors (`docs/regulatory.md` §3).
- Places far from the two sensors (`docs/fairness.md` §1). The two sites are 9.5 km apart.
- Medical or individual exposure decisions.
- Other cities (Lagos is a stretch goal only; no data used).
- Horizons other than the next day, or decision times earlier than 18:00 (features assume an 18:00
  cut-off, `config.DECISION_HOUR`, confirmed in #23).
- Don't use this model to rank which Accra neighbourhoods are cleaner than others, and don't use it
  to measure someone's long-term health exposure.

## 4. Factors

- **Site:** two positions, `5.651_-0.186` (merged co-located sensors) and `5.568_-0.206`
  (one sensor). Results are reported per site because the user acts for one place.
- **Season:** Harmattan months (Nov–Feb, `config.HARMATTAN_MONTHS`) vs the rest of the year; almost
  all unhealthy days fall in the Harmattan.
- **Not evaluated:** groups of people. We hold no data about people (`docs/regulatory.md` §2), so
  effects on, for example, poorer neighbourhoods are discussed in `docs/fairness.md` §3 but not measured.

## 5. Metrics

- **Recall** (share of unhealthy days warned): the main metric, because a missed bad-air day is the
  worst error (`CLAUDE.md`).
- **Precision** (share of warnings that were right) and **warning rate**: so false alarms stay usable.
- **PR-AUC**: ranking quality on rare events. **Brier skill score vs persistence**: whether the
  chance shown in the app is better than the naive yes/no.
- **Uncertainty:** 95% week-block bootstrap intervals overall (`src/evaluate.py`), and 95% Wilson
  intervals for per-site recall (`src/fairness.py`).
- Always compared with the naive rule "tomorrow = today" (today's mean PM2.5 up to 18:00 above 35).

## 6. Evaluation data

The 2025/26 season (2025-09-30 to 2026-10-30), scored **once** after the model and threshold were
fixed: 480 site-days with a reading before 18:00, 48 of them followed by an unhealthy day
(`reports/results_final.csv`; `notebooks/05_final.ipynb`). The season has far fewer unhealthy days
than the training seasons (9% vs 27% and 35% of labelled rows, `reports/split_summary.csv`).

## 7. Training data

Seasons 2023/24 (train) and 2024/25 (validation), refitted together for the final model. Built from
the sensors.AFRICA archive by the data pipeline (#38, #39). See `docs/datasheet.md` (E1, #47).

## 8. Quantitative analyses

### 8.1 Overall (test season)

| | Final model | Naive rule | Difference [95% CI] |
|---|---|---|---|
| Recall | 0.60 [0.32, 0.78] | 0.65 [0.37, 0.79] | −0.04 [−0.14, +0.05] |
| Precision | 0.74 [0.43, 0.90] | 0.66 [0.35, 0.82] | +0.08 [−0.00, +0.19] |
| PR-AUC | 0.73 [0.40, 0.89] | 0.68 [0.32, 0.87] | +0.05 [−0.01, +0.14] |
| Brier skill vs persistence | 0.35 [0.19, 0.48] | 0 | |
| Warning rate | 0.08 | 0.10 | |

Sources: `reports/results_final_ci.csv`, `reports/results_final.csv` (`scripts/train_final.py`).

**The recall target was not met.** The threshold was set for recall 0.80 on validation folds
(reached 0.80 there, `reports/final_threshold.json`), but the test season gave 0.60. The model is not
clearly better or worse than the naive rule on recall; its chance is better calibrated (Brier skill
0.35). Recall dropped in 2025/26 for a few reasons: the Harmattan season was much cleaner
overall, the bad days happened in short bursts instead of long stretches, the two sensors drifted
apart in how they read, and four bad days didn't even have sensor readings ready by the 18:00
cutoff (`reports/fairness_by_site.csv`).

### 8.2 By site and season (test season)

| Group | Unhealthy days | Model recall (95% CI) | Model precision | Naive recall |
|---|---|---|---|---|
| Site 5.651_-0.186 | 39 | 0.74 (0.59–0.85) | 0.78 | 0.74 |
| **Site 5.568_-0.206** | **9** | **0.00 (0.00–0.30)** | 0.00 | 0.22 |
| Harmattan months | 44 | 0.66 (0.51–0.78) | 0.78 | 0.70 |
| Other months | 4 | 0.00 (0.00–0.49) | 0.00 | 0.00 |

Source: `reports/fairness_by_site.csv` (`scripts/make_fairness.py`). Full analysis and the proposed
per-site threshold mitigation: `docs/fairness.md` §2 (E3, #48). **Mitigation result** (per-site thresholds chosen on the rolling folds, applied once to the test
season): 5.568_-0.206 goes from 0 to 2 of 9 scored bad days caught (false alarms 2 → 4); overall
29 → 30 of 48 (`reports/fairness_by_site.csv`; produced by
`python scripts/make_fairness.py --mitigation`).

## 9. Ethical considerations

- **Uneven protection:** the model caught none of the 12 unhealthy test days at 5.568_-0.206 (9 it
  scored, plus 3 with no reading before 18:00). A school there would have had no warning all season (`docs/fairness.md` §2).
- **Coverage:** most of Accra is far from both sensors (`docs/fairness.md` §1).
- **Proxies:** no site or location feature; the risk lies in sensor placement and sensor level
  (`docs/fairness.md` §3).
- **Over-trust:** the warning must read as advice, not an official EPA alert (`docs/regulatory.md` §3).
- **Privacy:** no personal data (`docs/regulatory.md` §2).
- The biggest issue is uneven protection: one site caught zero bad days while the other caught most
  of them, and huge parts of the city have no sensor at all. If a school relies on an app that
  quietly misses every bad day in their area, kids end up exercising outside in unhealthy air.

## 10. Caveats and recommendations

- Two sites and one test season with 48 unhealthy days: wide intervals; treat per-site numbers as
  indicative.
- The label depends on uncorrected low-cost sensors that over-read in humid air (`docs/datasheet.md`
  §3); the sensor check against the US Embassy reference monitor is **not yet done**.
- The 18:00 decision time is confirmed (#23); the recall target (0.80) is provisional (#24).
- April–September 2025 is missing, so training holds only one full dry-to-wet transition (2024);
  the 2025 one falls in the gap.
- We should check our sensors against an official reference monitor, add per-site thresholds or
  reliability notes in the app, retrain the model with the 2025/26 season included, and eventually
  get sensors placed in more neighbourhoods.

---

## AI-use declaration

Claude Code wrote the analysis code, drafted the document skeletons, checked the figures in the repository, and put my text into the files, correcting figures and spelling. I gathered the evidence points, and Gemini wrote the prose text based on my notes. I reviewed and edited everything before committing. No private or personal data were uploaded to any AI tool.
