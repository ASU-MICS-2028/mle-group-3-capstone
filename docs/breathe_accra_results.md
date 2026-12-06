# Outside check at the Breathe Accra sites: results

Run once on Sat 5 Dec 2026 (10:36 GMT) by `scripts/breathe_accra_check.py`, under the rules
in `docs/breathe_accra_check.md` (written before the download, with an addendum before scoring).
Every number below comes from the files in `reports/breathe_accra/`. Nothing was changed after
the results were seen.

## What was checked

The saved model (logistic regression, warning line 0.4995), **unchanged**, against the simple
rule (warn if today's PM2.5 before 18:00 is above 35), at 15 Breathe Accra sites it never saw.
Main period: evenings from 1 Sep 2025 to 30 Nov 2026. Our own test season covers
1 Oct 2025 to 30 Oct 2026 (`reports/test_predictions.csv`), so the periods overlap but are not
identical.

## Step 1: the instruments (`step1_instruments.csv`)

Daily means on days both sensors had a full day, from 20 Aug 2024. Ratio = Breathe Accra ÷ ours.

| Breathe Accra site | Our site | Shared days | Ratio of means | Correlation | Days above 35: ours vs theirs |
|---|---|---|---|---|---|
| Kwame Nkrumah Circle (0.9 km) | south `5.568_-0.206` | 279 | 1.17 | 0.91 | 15% vs 24% |
| Madina Zongo Junction (3.3 km) | north `5.651_-0.186` | 270 | 1.01 | 0.78 | 30% vs 21% |
| Tetteh Quarshie Interchange (3.7 km) | north `5.651_-0.186` | 276 | 0.69 | 0.92 | 28% vs 8% |

The pairs rise and fall together (correlation 0.78 to 0.92), but there is no single offset:
one site reads higher than ours, one about the same, one lower. Each pair differs in place as
well as instrument, so this check cannot separate the two. As agreed, nothing was adjusted.

## Step 2: scoring, main period (`step2_sites_main.csv`)

| Site | Evenings | Bad days | Model: caught / false alarms | Simple rule: caught / false alarms | Recall, model vs rule |
|---|---|---|---|---|---|
| Dansoman Roundabout | 121 | 12 | 9 / 2 | 10 / 1 | 75% vs 83% |
| Kwashieman Presby Church | 244 | 0 | 0 / 0 | 0 / 0 | withheld (under 10 bad days) |
| West Hills Mall | 223 | 8 | 3 / 5 | 4 / 4 | withheld (under 10 bad days) |
| Ashaley Botwe School Junction | 202 | 5 | 2 / 1 | 3 / 2 | withheld (under 10 bad days) |
| 37 Lorry Station | 214 | 13 | 3 / 2 | 5 / 5 | 23% vs 38% |
| Graphic Road | 130 | 19 | 4 / 5 | 6 / 8 | 21% vs 32% |
| Lapaz Intersection | 246 | 4 | 0 / 1 | 2 / 3 | withheld (under 10 bad days) |
| Madina Zongo Junction | 127 | 24 | 19 / 4 | 18 / 5 | 79% vs 75% |
| Agbogbloshie | 125 | 73 | 47 / 18 | 48 / 22 | 64% vs 66% |
| Makola | 137 | 24 | 14 / 5 | 15 / 16 | 58% vs 62% |
| Osu Oxford Street | 146 | 0 | 0 / 0 | 0 / 0 | withheld (under 10 bad days) |
| Nima Market | 138 | 2 | 0 / 2 | 0 / 5 | withheld (under 10 bad days) |
| Kaneshie Market | 130 | 11 | 6 / 4 | 6 / 6 | 55% vs 55% |
| Kwame Nkrumah Circle | 111 | 11 | 3 / 2 | 5 / 7 | 27% vs 45% |
| Tetteh Quarshie Interchange | 128 | 3 | 0 / 1 | 1 / 3 | withheld (under 10 bad days) |
| All 15 pooled | 2422 | 209 | 110 / 52 | 123 / 87 | 53% vs 59% |

Recall is withheld where a site had fewer than 10 bad days (7 sites); every site had at least
100 scored evenings (111 to 246).

**Pooled, with 95% intervals** (`step2_ci.csv`; whole weeks resampled, 2000 times, seed 42):

| | Model | Simple rule | Model minus rule |
|---|---|---|---|
| Recall (share of bad days warned) | 53% (42% to 60%) | 59% (46% to 67%) | −6 points (−10 to −1) |
| Precision (share of warnings that were right) | 68% (58% to 77%) | 59% (47% to 66%) | +9 points (+3 to +16) |

**Matched comparison** (`step2_matched.csv`): with its line lowered to 0.3835, the model catches
the same 123 bad days as the simple rule, with 76 false alarms against the rule's 87.

**For comparison, our own test season** (`reports/results_final_ci.csv`, 480 evenings, 2 sites):
model minus rule was −4 points of recall (−14 to +5) and +8 points of precision (about 0 to +19).

## Context period (`step2_sites_context.csv`)

20 Aug 2024 to 31 Aug 2025. Not cleanly out of time: the model was trained on our own sites up
to 17 Mar 2025. Pooled: 2,929 evenings, 551 bad days. Model caught 396 with 107 false alarms
(recall 72%, precision 79%); the simple rule caught 430 with 160 false alarms (78%, 73%).

## Data quality (`coverage_and_qc.csv`)

Every blanked day was `stuck_zero`: over half the day's readings were exactly 0, a sensor fault.
The flatline rule flagged nothing. Most affected: Kaneshie Market 83 days (Sep to Dec 2024),
Kwame Nkrumah Circle 80 (mostly Jun to Sep 2025), Ashaley Botwe 71 (including 28 in Dec 2025).

## Limits

- Not blind: we had already seen the 2025/26 season at our own two sensors.
- Different instrument (Clarity) and one sensor per site; Step 1 shows readings differ by place
  and make in ways we cannot separate.
- Seven sites had too few bad days to judge recall; one site (Agbogbloshie) has 73 of the 209
  pooled bad days, so the pooled figures lean on it.
- Not checked: whether OpenAQ's `datetime` marks the start or the end of each reading's
  averaging period. It does not affect leakage (only hours before 18:00 are used either way).
- Intervals assume weeks are independent of each other.

## What it means

> **DRAFT by Claude, 5 Dec, for Eric to check and rewrite.** Each claim below has its source in
> the sections above. Before this goes into the report: read it against the numbers, change
> anything you would not say out loud in the oral defence, and declare the help in the AI-use
> declaration. `[CHECK]` marks a judgement that is yours to make.

**Does the model travel?** Mostly, yes. At 15 sites it had never seen, the model behaved the way
it did at our own two sensors. It caught slightly fewer bad days than the simple rule (110
against 123 of 209) and raised far fewer false alarms (52 against 87). On our own test season
the gaps were 4 points of recall and 8 points of precision; here they are 6 and 9. With 2,422
evenings instead of 480, both gaps are now clearly different from zero. Both methods scored
about 6 points lower here than at home. Because the simple rule dropped as much as the model,
we read that as harder conditions (a different sensor make, and bad days that vary more from
place to place), not as the model breaking down away from home. `[CHECK: do you agree with this
reading? The other reading is that the model is a little worse away from home.]`

What the model adds over the simple rule is not more catches. It is fewer wasted warnings: set
to catch the same 123 bad days, it raises 76 false alarms against the rule's 87.

**Who is missing?** Bad air is not shared evenly across Accra. In the same 15 months,
Agbogbloshie had 73 bad days out of 125 evenings, while Kwashieman and Osu had none. Our
app warns from two sensors, so a school far from both gets a warning about someone else's air.
A school near Agbogbloshie would likely be warned less often than its air deserves; a school
near Osu more often. The people most exposed are the ones our sensors speak for least. The check
also shows that the model itself copes when it is given a local reading, so the gap is the
number and placing of sensors more than the model. This repeats what we saw at home: our own
south site had none of its 12 bad days caught in the test season, and the simple rule caught 2
(`reports/fairness_by_site.csv`).
`[CHECK: is "warned less often than its air deserves" fair? It assumes Agbogbloshie's
readings are right, and we could not separate place from sensor make in Step 1.]`

**What the report and the app should say.** The report should say the model was checked,
unchanged, at 15 more places, that it kept the same trade-off, that per-site results vary
widely, and that seven sites had too few bad days to judge. The app should name the sensor a
warning comes from and how far away it is, and say that air a few kilometres away can be very
different. It should not suggest one warning covers the whole city. As future work, a school
could be warned from its nearest Breathe Accra sensor. That needs a live data feed, not a new
model: the model already worked there unchanged. `[CHECK: do you want to promise this as future
work in the report?]`
