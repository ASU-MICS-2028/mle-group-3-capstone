# Experiments: what we tried, and what it showed

Rules: `docs/experiment_protocol.md`, committed before the first run (2a27cfd). Code:
`src/experiments.py`. Rebuild everything in this folder with
`python scripts/run_experiments.py --old-daily data/processed/daily_pm25_2019_2021.csv`
(several minutes; leave out `--old-daily` to skip T1; how that file is built: `data/README.md`).
Every experiment uses the tuning period only. The test season is dropped before any
experiment code sees it. Scored rows: 664 site-days from the monthly folds, March 2024
to March 2025, 166 of them bad.

This file is a record of results for the team. Report text built from it must be in
our own words.

## Headline

**No challenger beat the current model by more than chance, so the current model
stays.** This holds even without the multiple-testing correction: no uncorrected 95%
interval, on any of the three metrics, lies above zero either. On this data, next-day risk is mostly
explained by today's level and the last few days. Every honest variant lands within
about 0.01 PR-AUC of the current model.

## Results (`experiments.csv`, `paired_vs_current.csv`)

| Experiment | A. PR-AUC | B. Brier skill vs persistence | C. PR-AUC on clean-today days | Adopted |
|---|---|---|---|---|
| Naive rule (tomorrow = today) | 0.884 | 0 (reference) | 0.315 | n/a |
| R1 logistic on today's reading only | 0.881 | 0.145 | 0.287 | reference |
| **Current final model** | **0.891** | **0.263** | **0.448** | stays |
| F1 cross-site signal | 0.892 | 0.263 | 0.459 | no |
| F2 longer memory | 0.892 | 0.271 | 0.460 | no |
| M1 log-normal regression | 0.883 | 0.214 | 0.398 | no |
| M2 onset weighting | 0.888 | 0.262 | 0.424 | no |
| M3 recency weighting | 0.886 | 0.254 | 0.429 | no |
| M4 ensemble LR + boosting | 0.896 | 0.278 | 0.465 | no |
| M5 monotonic boosting | 0.893 | 0.263 | 0.451 | no |
| T1 more data (2019 to 2021) | 0.890 | 0.268 | 0.431 | no |

Eight challengers, three metrics, so the corrected level is 1 − 0.05/(3 × 9) = 99.81%
(K counts the allowed combined challenger, which was not needed). The best point estimate
is M4: +0.005 PR-AUC (corrected interval −0.006 to +0.037; uncorrected 95% −0.002 to
+0.021). Figure: `reports/figures/experiments_paired.png`.

**T1, more data.** The 2019 to 2021 archive turned out to be one reference-grade BAM 1020
(sensor 1495, 408 labelled days, 78 above 35; `data/README.md`). Adding it to every
fold's training rows changed PR-AUC by −0.001 (corrected interval −0.017 to +0.014). Two
more Harmattans did not help. Two readings, which this test cannot tell apart: the model
had already learned what persistence can teach, or the different instrument (reference
monitors read lower than low-cost sensors) blurred what the extra days could add.

**A fairer baseline (R1).** The review asked for a reference better than yes/no
persistence. A logistic model on today's reading alone has Brier skill 0.145 against
persistence. The current model reaches 0.263. So against R1 its skill is
1 − (1 − 0.263) / (1 − 0.145) ≈ **0.14**. The other seven inputs earn that much.

## What leakage would have done (`experiments.csv`, kind "leakage demo")

| Leak | PR-AUC | Brier skill | Honest value |
|---|---|---|---|
| L1 random split, current model | 0.894 | 0.288 | 0.891 / 0.263 |
| L1 random split, random forest | 0.898 | 0.296 | 0.891 / 0.253 (time folds) |
| L2 today = full-day mean (includes after 18:00) | 0.898 | 0.283 | 0.891 / 0.263 |
| L3 tomorrow's archived CAMS added | 0.893 | 0.262 | 0.891 / 0.263 |

L1 and L2 look better than the honest score, by about as much as the best honest
"improvement" (M4: +0.005 PR-AUC, +0.015 Brier skill). So a careless pipeline could
have reported a gain that was really a leak. L3 gains nothing: CAMS adds little even when it sees tomorrow.

## Diagnostics

**D1, onset days** (`d1_onset_separation.csv`). On days that are clean so far, the
PM2.5 history separates "bad tomorrow" well on its own (ROC-AUC 0.92 for the 3-day
mean, 0.91 for today so far). Weather drivers barely do (0.41 to 0.58, where 0.5 is
chance). CAMS PM2.5 does somewhat (0.77), but adding CAMS to the PM2.5 history did not
help in M3 (`reports/results_feature_sets.csv`). The onsets we
can catch are near misses: days just under 35 that tip over. A jump from a low day
has no sign in these inputs.

**D2, recall by season** (`d2_threshold_by_month.csv`). At the deployed threshold
(0.4995), validation recall was 0.88 in Harmattan months but **0.57 in the other
months** (precision 0.86 and 0.56). The pooled 0.80 came mostly from Harmattan. This
does not explain the lower test recall (0.60): 44 of the 48 scored test bad days fell in
Harmattan months, where test recall was 0.66 (`results_final.csv`). Most of the drop
happened within Harmattan. (Corrected 2 Dec: an earlier version said the many
non-Harmattan test days explained it. Recall counts bad days, not days.)

**D3 and D4, the cost of more recall** (`d3_recall_targets.csv`,
`d4_recall_targets_by_season.csv`). Pooled folds: going from recall 0.80 to 0.90
catches 17 more bad days for 17 more false alarms. By season, reaching recall 0.80
needs threshold 0.64 in Harmattan (12 false alarms, precision 0.89) but 0.30 in the
other months (28 false alarms, precision 0.55). The thresholds here are set on the
same rows they are scored on, so they are optimistic. They inform the cost-matrix
decision (#24); they do not set the threshold.

## Round 2: forecasting on more evenings (C1)

Rules: protocol section "Round 2", committed (654b43b) before the run. The current rule
needs 14 hours of readings before 18:00; C1 also forecasts with 6 to 13. The model is
not retrained; on evenings that already had a forecast, C1's is identical.

**Validation folds** (`round2_c1_coverage.csv`): 683 labelled evenings, 169 bad, at the
deployed threshold 0.4995 unless stated.

| Arm | Evenings with a forecast | Caught | Missed | False alarms | Recall over all bad days |
|---|---|---|---|---|---|
| Current (14 hours) | 664 | 133 | 36 | 37 | 0.787 |
| C1 (6 hours) | 681 | 135 | 34 | 37 | 0.799 |
| C1 at equal false alarms (threshold 0.4940) | 681 | 136 | 33 | 37 | 0.805 |

The 17 added evenings include 3 before bad days: 2 caught, 1 missed, no false alarms.
Both adoption checks hold, so **C1 is adopted**. The evidence is a handful of evenings.
At equal false alarms, one of the three extra catches comes from the slightly lower
threshold, not from the added evenings.

**Test season, another look** (`round2_c1_test_another_look.csv`; the protocol allows
it only after adoption, and the test season had been scored before). Of 562 labelled
evenings (52 bad), C1 gives a forecast on 525 instead of 480. The 45 added evenings
include 3 before bad days; C1 warned on none of them and raised no false alarm. Catches
stay at 29 of 52. **On the test season C1 widens coverage but catches no extra bad
day.**

## Round 3: a small neural network (N1, N2)

Asked by the lecturer: would a small neural network beat the classical model? Registered
in `docs/experiment_protocol.md` before the run. Code: `src.experiments.neural_net`,
`scripts/run_neural_net.py` (about 4 minutes). Same folds, rows and metrics as round 1;
test season not loaded. Each network is the average of 5 seeds.

| Model | A. PR-AUC | B. Brier skill vs persistence | C. PR-AUC on clean-today days | Adopted |
|---|---|---|---|---|
| Naive rule (tomorrow = today) | 0.884 | 0 (reference) | 0.315 | n/a |
| **Current final model** | **0.891** | **0.263** | **0.448** | stays |
| N1 neural net, 16 units | 0.886 | 0.255 | 0.457 | no |
| N2 neural net, 32 + 16 units | 0.820 | 0.024 | 0.300 | no |

Corrected level 99.17% (K = 2). Files: `round3_neural_net.csv`,
`round3_paired_vs_current.csv`.

- **N1 (one layer of 16) ties the current model.** Every difference is within noise:
  PR-AUC −0.005 (corrected interval −0.021 to +0.016).
- **N2 (two layers) is worse, and the gap is larger than chance** on PR-AUC (−0.071,
  −0.154 to −0.018) and Brier skill (−0.239, −0.462 to −0.046). Its stated chances are
  barely better than "tomorrow = today". With about 1,000 training days and 8 inputs, the
  bigger network fits noise in the training months.
- **Reading:** a network adds nothing here. The signal is close to linear in recent PM2.5,
  so logistic regression already captures it, and it can explain each warning. This
  matches the brief: a well-validated, explained classical model beats an unexplained
  network.

## Not tried, and why

- Another grid of model settings: done in M5 (81 candidates, `results_cv.csv`).
- Archived weather or CAMS for tomorrow: leakage (see L3).
- A 24-hour rolling mean ending at 18:00: needs a change to the data build, and
  today-so-far plus yesterday already carry most of it.
- M1 with log-scale inputs: not pre-registered, so not run after seeing M1's result.
