# Outside check at the Breathe Accra sites: rules

Written on Fri 4 Dec 2026 at 23:22 GMT, **before** any Breathe Accra file was downloaded or
any result was looked at. Nothing below may change after scoring starts. Anything tried
after that is labelled exploratory in the write-up.

Correction (5 Dec 2026): earlier on 4 Dec (20:52 to 20:57 GMT) one daily file per site was
opened to read its column names, site name, coordinates, units and parameter list. No PM2.5
values were printed or looked at. The bulk download came after these rules.

## The question

Does the saved model (`models/final_model.joblib`: logistic regression on 8 PM2.5-history
inputs, warning line 0.4995), **unchanged**, warn about tomorrow's bad air as well as the
simple rule (warn if today, up to 18:00, is over 35 µg/m³) at 15 places it was never trained
on?

This is a check of how far the model travels, not a way to improve it. It answers part of
the question "who is missing?" for the ethics pack (`docs/fairness.md`).

## Honest limits, stated in advance

- **Not blind.** The places are new, but we have already seen the 2025/26 season at our own
  two sensors.
- **A different instrument.** Breathe Accra uses Clarity sensors; our sites use Plantower
  PMS5003 sensors (sensors.AFRICA). The same air may read differently.
- **One sensor per site.** There is no co-located backup, so a fault blanks the site.

## Data

- Source: OpenAQ's public archive (no key), location ids 3025580 to 3025594, the Breathe
  Accra network. Downloaded byte for byte to `data/raw/openaq/` by
  `scripts/download_breathe_accra.py`.
- Licence: recorded per site in `data/README.md`. A site whose licence is not an open
  licence is dropped before scoring.
- The readings are put into the same columns as our sensors.AFRICA raw files and run through
  the **same** `src/data.py` steps (time zone, the 500 µg/m³ ceiling, stuck-sensor flags,
  the 18-hour rule for a full-day mean, the cut-off hours before 18:00) and the same
  `src/features.py` inputs. No rule is tuned for these sites.

## Periods

- **Main result:** evenings from 1 Sep 2025 (`config.TEST_START`) to the last date with a
  next-day label.
- **Context only:** 20 Aug 2024 to 31 Aug 2025, reported separately. The model was trained on
  our own sites up to 17 Mar 2025, so this period is not cleanly out of time.

## Step 1: compare the instruments (changes nothing)

On days both have a valid full-day mean, from 20 Aug 2024 on:

- Kwame Nkrumah Circle (3025593, 0.9 km) against our south site `5.568_-0.206`;
- Madina Zongo Junction (3025587, 3.3 km) and Tetteh Quarshie Interchange (3025594, 3.7 km)
  against our north site `5.651_-0.186`.

Report: days shared, ratio of means, correlation, and the share of days above 35 at each.
**Whatever the result, Breathe Accra values are not adjusted and the threshold stays 35.**
Any offset is reported as a limitation.

## Step 2: score

For each site, and for all sites pooled, in the main period:

- bad days, caught, missed, false alarms, recall and precision for the saved model at 0.4995
  and for the simple rule;
- pooled only: the model's false alarms when it catches as many bad days as the simple rule
  (the matched comparison used in `reports/experiments/`);
- pooled only: 95% intervals for recall, precision and model minus simple rule, from
  `block_bootstrap_ci` in `src/evaluate.py` (whole weeks resampled, 2000 resamples, seed
  `config.SEED`), as in `results_final_ci.csv`.

A site with fewer than `config.MIN_SITE_LABELLED_DAYS` (100) labelled evenings, or fewer than
`config.FAIRNESS_MIN_POSITIVES` (10) bad days, is listed with its counts but given no recall
figure, as in `docs/fairness.md`.

## Reporting

- All 15 sites are reported, good or bad.
- No change to the model, the line, the data rules or the period after seeing results.
- The write-up says what the check can and cannot show (see limits above).

## Allowed before scoring

Downloading, counting files and days with data per site, and the licence check. Not
allowed before these rules are in place: looking at PM2.5 levels or bad days at these sites.

## Addendum: details fixed before scoring (5 Dec 2026, 10:34 GMT)

Written after Eric's OK to run Steps 1 and 2 and **before** any PM2.5 level at these sites was
read. These settle points the rules above left open. They do not change any rule.

- **Data steps.** `src.data.daily_aggregate`: time zone, the 0 to 500 µg/m³ range, the 18-hour
  rule (and 14 of the 18 hours before the cut-off), and the stuck-sensor flags. These are the
  steps listed above. The cross-site spike check and the co-located merge in
  `build_daily_file` are **not** applied: they were designed for our two positions, and each
  Breathe Accra site has one sensor.
- **Model.** `models/final_model.joblib` with the threshold and feature list from
  `models/final_model.json`. Model warns when its probability is 0.4995 or more; the simple rule
  warns when `pm25_today` (the mean before 18:00) is above 35. Only evenings with a label and
  a `pm25_today` are scored, as in `src.final.score_test`. No weather file is used (the model's
  8 inputs are PM2.5 history only).
- **The 100 and 10 bars.** Counted per site and period on scored evenings (label and
  `pm25_today` both present), and bad days among them. Below either bar: counts shown, recall
  withheld.
- **Pooled** means all 15 sites together, including any below the bars.
- **Periods.** Main: evenings dated 1 Sep 2025 or later. Context: evenings dated 20 Aug 2024 to
  31 Aug 2025 whose next day is before 1 Sep 2025 (the same purge as `src.validation.season_split`).
- **Step 1.** Ratio of means = Breathe Accra mean ÷ our sensor's mean, both over the shared days
  only. Correlation = Pearson, on daily means. Our values come from the committed
  `data/processed/daily_pm25.csv`.
- **Matched comparison.** `src.evaluate.threshold_for_recall` on the model's probabilities at the
  simple rule's pooled recall; report the model's caught, false alarms and recall at that line
  (ties can push recall a little above the target).
- **Also reported, without changing anything:** days blanked per site by `qc_flag`; that the
  main period runs to 30 Nov 2026, while our own test season ends in Oct 2026.
- **Not reported in this check:** PR-AUC, Harmattan splits, per-site intervals, offset-adjusted
  reruns. Anything like that later is labelled exploratory.
- Results go to `reports/breathe_accra/`. Step 1 is written to file before Step 2 is run.
