# Experiment protocol (written before any experiment was run)

Frozen on 2 Dec 2026, in the commit that adds this file. Its git date is the proof
that the rules below came first. Results go in `reports/experiments/`. If a rule
changes later, add a dated note at the bottom saying what changed and why. Never edit
a rule in place.

## The question

Can any change that is free of leakage beat the current final model? The current
model is logistic regression, C = 0.1, no class weights, on the 8 `PM_FEATURES`
(`reports/selected_model.json`). The bar is to beat it on the validation folds, by
more than chance.

## What is already known (so it is not repeated)

- 81 candidates (5 model families, small grids, 2 feature sets) all score within
  about 0.01 PR-AUC of the "tomorrow = today" rule on the folds
  (`reports/results_cv.csv`). Another grid search would only find a winner by luck.
- CAMS and ERA5 drivers did not help (`reports/results_feature_sets.csv`).
- The weak spot visible in validation is onset days (today clean, tomorrow bad).
  Current model: onset recall at matched recall 0.38 on the folds
  (`reports/results_cv.csv`).

## Data rules (leakage)

1. **The test season (from 2025-09-01) is not loaded while experimenting.** Every
   experiment uses rows dated before 2025-09-01 only.
2. **Same folds as M5.** Each month from March 2024 to March 2025 is predicted by a
   model trained only on earlier days. Training labels that fall inside the predicted
   month are purged (`src/tuning.monthly_folds`).
3. **Decision-time features only.** For day D, a feature may use readings before
   18:00 on day D and full days up to D-1. Cross-site features use the other site's
   `pm25_to_cutoff`, never its `pm25_mean`. Every new feature gets the existing test:
   changing anything after the cut-off leaves day D's feature unchanged.
4. **No archived D+1 weather or CAMS.** Archived values for tomorrow are built after
   the fact, not the forecast a user saw (`docs/leakage_check.md`).
5. **The app must be able to compute the feature at 18:00.** ERA5 arrives about five
   days late, so ERA5-based features cannot win.
6. **Anything fitted is fitted inside the fold** (imputers, scalers, weights,
   calibration, the residual spread of a regression), on that fold's training rows.

## Metrics (fixed in advance)

All are computed on the pooled out-of-fold predictions (664 site-days).

- **A. PR-AUC on all fold rows.** Ranking quality, independent of any threshold.
- **B. Brier skill score against persistence.** How good the stated chances are.
- **C. PR-AUC on clean-today rows** (today's PM2.5 so far at or below 35). This
  isolates onset days, where the naive rule is wrong by construction.

## Adoption rule (fixed in advance)

A challenger replaces the current model only if all three conditions hold:

- for at least one of A, B or C, the paired week-block bootstrap interval of
  (challenger minus current) lies entirely above zero;
- neither of the other two estimates is worse by more than 0.01;
- it can be served by the app at 18:00.

The interval is widened for multiple testing (Bonferroni). With K challengers and 3
metrics, the level is 1 - 0.05 / (3K), using 4000 bootstrap draws. If several pass,
`src.tuning.select_final` picks among them: best A within 0.005, then best B, then
the simplest. If none passes, the current model stays, and the experiments are
reported as honest negative results. That is a likely outcome, and a valid finding.

One combined challenger is allowed: all passing changes together. It must pass the
same rule against the current model.

## Experiments

**Diagnostics** (no new models)

- **D1.** On clean-today rows from the tuning period, how well does each existing
  feature separate onset days from clean days, on its own (ROC-AUC)? If nothing
  separates them, no classifier built on these inputs will catch onsets.
- **D2.** Recall and precision at the deployed threshold (0.4995), per fold month,
  grouped into Harmattan and the other months, with each group's base rate. This
  asks whether a threshold chosen in a high-prevalence season carries over to a
  low-prevalence one.
- **D3.** Recall, precision and warning rate at recall targets 0.70 to 0.90. This
  feeds the Problem lead's cost matrix (#24); it does not set the target.

**Challengers** (one change at a time, against the current model)

- **F1. Cross-site signal.** Add the mean `pm25_to_cutoff` of the other sites today.
  Hypothesis: regional episodes reach both places, so the other place's reading adds
  information on onset days.
- **F2. Longer memory.** Add the 14-day mean, the maximum of the last 3 days, and
  days since the last bad day. Hypothesis: episodes cluster, and a recent episode
  raises tomorrow's risk even after a clean day.
- **M1. Log-normal regression.** Predict log PM2.5 for tomorrow (ridge regression),
  then turn it into a probability with the normal distribution of the training
  residuals: P(PM2.5 > 35) = 1 - Phi((log 35 - mean) / sd). Hypothesis: learning
  from the actual level ("how bad"), not just bad or not bad, uses more information
  from few days.
- **M2. Onset weighting.** Give clean-today training rows 3 times the weight.
  Hypothesis: the model spends its effort on the hard regime.
- **M3. Recency weighting.** Weight training rows by 0.5 to the power (age in days /
  180). Hypothesis: recent behaviour matters more when sensors and seasons drift.
- **M4. Small ensemble.** Average the probabilities of the current model and gradient
  boosting (depth 2, 100 trees, no class weights), the best boosting model in M5.
  Hypothesis: two different kinds of error partly cancel.
- **M5. Monotonic gradient boosting.** The same boosting model, constrained so
  predicted risk never falls as any PM2.5 input rises. Hypothesis: the physics is
  known, so constraining the model cuts overfitting on few days.
- **T1. More training data.** Add the 2019/20 and 2020/21 seasons from the same
  archive (17 months, Nov 2019 to Mar 2021) to the training side of every fold. The
  folds and scored rows are unchanged. Hypothesis: two more Harmattans to learn from.
  These months are all before every scored day, so they cannot leak the future. Runs
  only if the files can be downloaded and pass the same quality checks.

**What leakage would have done** (never eligible, shown only to measure the lie)

- **L1.** Random 5-fold split instead of time folds (current model, and a random
  forest that can memorise neighbouring days).
- **L2.** "Today" taken as day D's full-day mean, which includes the evening and night
  after the 18:00 decision.
- **L3.** Tomorrow's archived CAMS PM2.5 and dust added as features.

Each is scored on the same rows as the honest folds, so the gap is the size of the
lie.

## The test season afterwards

The test season was scored once on 30 Nov (`reports/results_final.csv`). It was
re-run, unchanged, during the 1 Dec rebuild. If no challenger is adopted, it is not
touched again. If one is adopted, the test season is scored one more time, for that
model only. The results go in new files beside the 30 Nov ones, labelled as a second
look. The report must say that the test season had been seen before, and that the
weakness on onset days was also visible in validation. With 48 bad test days, a small
gain will not be distinguishable from noise there. The report should say that too.

## What is not decided here

The recall target (`config.RECALL_TARGET`, provisional 0.80) is the Problem lead's
decision (#24). D3 informs it. No experiment chooses it.

## Changes after freezing

- **2 Dec 2026, one reference added (not a challenger).** R1: logistic regression on
  today's PM2.5 so far only. The 1 Dec review asked for a fairer baseline than the
  yes/no persistence reference behind the Brier skill. R1 shows how much the other
  seven inputs add. It cannot be adopted and does not change K.
- **2 Dec 2026, after the first full run (none adopted), two reporting additions.**
  Neither changes the adoption rule or K. D4: recall, precision and false alarms at
  each recall target, computed separately for Harmattan months and the other months.
  D2 showed recall at the shared threshold was 0.88 in Harmattan but 0.57 in the
  other months, so this informs the cost-matrix decision (#24). It does not set a
  threshold. Also reported for each challenger: the uncorrected 95% interval, to
  show how much the multiple-testing correction matters. Adoption still uses the
  corrected interval.
- **2 Dec 2026, T1 data arrived (written before T1's result was seen).** The 2019
  to 2021 files hold one instrument only: sensor 1495, a BAM 1020 (a reference-grade
  beta attenuation monitor) at 5.58, -0.17, one reading per hour. 16 of 17 months
  downloaded (March 2020 is missing). Built with the unchanged pipeline:
  377 labelled days, 72 above 35, 4 Dec 2019 to 21 Mar 2021. This is a different
  kind of instrument from the low-cost sensors we score. Low-cost sensors usually
  read higher, so "above 35" is not the same event on both. T1 runs as registered,
  and its result must be read with that caveat. The data was not adjusted to
  match, because any adjustment would be a new choice made after seeing the data.
- **2 Dec 2026, March 2020 arrived before T1 had finished running.** The first T1 run
  was stopped unfinished, with no results read. T1 runs on all 17 months: 408 days
  with a valid mean, 78 of them above 35.

## Round 2: forecast on more evenings (written 2 Dec 2026, before any round 2 run)

**Why a second round, and why only this.** Round 1 tried new inputs, other learners
and older data; none beat the current model, so none of those is tried again. While
building the website on 2 Dec we saw that 4 of the 52 test-season bad days had no
forecast at all: on the evening before, the sensors had fewer than 14 hours of
readings before 18:00, which the current rule needs. That idea came from looking at
the test season. If it is adopted, the test season gets another look, and the report
must say where the idea came from. Before writing this, we counted on the training
and validation seasons only: 42 of 1002 labelled evenings had no forecast, 12 of them
before a bad day. Their hours of readings before 18:00 were 0 (2 evenings), 2 (2),
3 (3), 6 (3), 7 (4), 8 (6), 9 (3), 10 (7), 11 (3), 12 (7) and 13 (2). So K below was
chosen knowing that 35 of those 42 evenings have 6 hours or more.

**The one candidate, C1.** Compute the cut-off values (`pm25_to_cutoff`,
`pm25_last6h`, `pm25_peak_hour`) when a sensor has at least K = 6 distinct hours of
readings before 18:00, instead of 14. Six is a third of the 18 hours before the
cut-off. Nothing else changes: the full-day mean, and so every label, still needs 18
hours, and the fault checks are the same. The relaxed file goes to `data/interim/`;
`data/processed/daily_pm25.csv` is not changed. The model is not retrained: in every
fold it is fitted on exactly the rows the current model uses. C1 only adds forecasts
on evenings where the current rule gives none. On every other evening its forecast is
the current model's, by construction.

**Rows scored.** Every labelled evening in the round 1 validation folds (one month at
a time, March 2024 to March 2025), including evenings with no forecast. No forecast
counts as no warning. Round 1 scored only evenings with a forecast, so a change in
coverage could not show there.

**Metrics.**
- Main: bad days caught at equal false alarms. Count the current model's false alarms
  at the deployed threshold (0.4995) on these rows. Find C1's lowest threshold whose
  false alarms are at or below that count, and count C1's catches there.
- Also reported: at 0.4995, catches, misses, false alarms and recall over all bad
  days, for both; and catches and false alarms on the added evenings alone.
- Not used: recall at a threshold tuned to a recall target, because tuning makes
  every arm reach the target.

**Adoption rule.** The added evenings are few (a few dozen at most in the folds), so a
resampling interval cannot clear zero; any interval is reported as description only.
C1 is adopted if both hold:
1. At equal false alarms, C1 catches at least one more bad day than the current model.
2. At 0.4995, on the added evenings, C1's warnings are right at least as often as
   wrong (extra catches at least equal to extra false alarms).
Both check direction, not proof. If C1 is adopted, the report must say the evidence
is a handful of evenings.

**If adopted.** The test season is scored a third time, for C1 only, in new files
labelled as a third look. Then the change goes into `src/config.py` and `src/data.py`,
the daily file, `src/predict.py`, the app, the website data, the fairness numbers and
the model card. A forecast made from fewer hours says so on screen.

**Not decided here.** The recall target (#24) stays with the Problem lead. More sensor
sites (for example Breathe Accra on OpenAQ) would be a separate round with its own
rules, written before its first run.

**An untouched check, if it comes.** On 2 Dec 2026 at 03:40 GMT the sensors.AFRICA
catalogue listed the November 2026 file at 2.2 MB, last modified 2 Nov. Earlier
months were refreshed on the 1st or 2nd of the next month, so whether it will be
completed is unknown. Nobody opens it before a model is final. If it fills, it is the
untouched check for whichever model is final.

## Round 3: a small neural network for comparison (written 10 Dec 2026, before any run)

**Why.** The lecturer asked whether a small neural network would do better than the
classical models. The brief allows "a small neural network where the data justifies
it". This round answers the question on the same footing as round 1. It is a
comparison: the deployed model is not changed by this round unless a network passes the
adoption rule below, which round 1's results make unlikely.

**The candidates, fixed now.** scikit-learn `MLPClassifier` (a multi-layer perceptron)
on the 8 `PM_FEATURES`, inside the same Pipeline as the current model (median fill
with "was missing" flags, then scaling), fitted inside each fold on that fold's
training rows. ReLU units, Adam, L2 penalty `alpha = 0.01`, at most 2000 iterations,
no early stopping (it would hold out a random, not a time-ordered, slice). Each network
is trained with 5 seeds (0 to 4) and the 5 probabilities are averaged, so the result
does not depend on one lucky starting point.

- **N1.** One hidden layer of 16 units.
- **N2.** Two hidden layers, 32 then 16 units.

No other sizes, penalties or learning rates are tried. Tuning a grid would only find a
winner by luck (see round 1).

**Rows, metrics and rule.** Exactly round 1's: the same monthly folds, 664 scored
site-days, metrics A, B and C, paired week-block bootstrap against the current model,
4000 draws. K = 2 (no combined challenger), so the corrected level is
1 − 0.05 / (3 × 2) ≈ 99.17%. The uncorrected 95% interval is also reported. The test
season is not loaded. If a network passes, the test season is scored once more for it,
in new files labelled as a further look, and the report says so.
