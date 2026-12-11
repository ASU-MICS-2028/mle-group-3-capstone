# Data audit: why does the model catch about 60% of bad days?

**Exploratory**, 5 Dec 2026. Describes the data; changes no model, warning line or rule, and
scores nothing new (the test season's predictions come from `reports/test_predictions.csv`).
Every number comes from `python scripts/data_audit.py`, which writes `reports/data_audit/`.
Seasons start on 1 September (2025/26 = the test season).

## 1. Did the model get worse? No: its ranking held (`ranking_skill.csv`)

ROC-AUC measures how well the model ranks risky evenings above safe ones, whatever the warning
line (0.5 is a coin toss, 1 is perfect). Validation folds: 0.956. Test season: 0.948.

## 2. The test season was a different year (`seasons.csv`, `independent_harmattan.csv`)

Share of Harmattan evenings (Nov to Feb) followed by a bad day:

| Season | South `5.568_-0.206` | North `5.651_-0.186` |
|---|---|---|
| 2023/24 | 61% | 56% |
| 2024/25 | 50% | 68% |
| 2025/26 (test) | 9% | 40% |

The drop is in the air, not just our sensors. The 15 Breathe Accra sites (independent Clarity
sensors) fell from a Harmattan mean of 33.9 to 26.8 µg/m³, and from 38% to 16% of days above 35;
14 of 15 sites were cleaner. Against the Breathe daily median, our south sensor read 1.07 times
the network in 2024/25 and 1.00 in 2025/26; our north site 1.20 and 1.32. So neither of our
sites read low against the city in the test year. CAMS (a model, not a sensor) also fell, from
about 33 to about 13 µg/m³.

## 3. Bad air came in short bursts, not long spells (`seasons.csv`, `test_bad_days.csv`)

Close calls are normal here: 32 of 47 bad days in 2025/26 were between 35 and 45 µg/m³, and 87
of 129 in 2024/25. What changed is where the bad days came from:

- 16 of 47 (34%) followed an evening that was clean before 18:00, against 15 of 129 (12%) in
  2024/25;
- when today was bad, tomorrow was bad on 31 of 46 evenings (67%), against 114 of 130 (88%).

So in the earlier year a bad day usually announced itself the day before; in the test year a
third of them did not.

Of the 19 test bad days the model missed, 15 were clean today **and** only just bad tomorrow
(35 to 45). Their next-day values ran from 35 to 49; 18 of the 19 were 42 or less. The model
caught 29 of 39 bad days at the north site and 0 of 9 at the south site.

## 4. Near 35, our sensors cannot reliably tell bad from fine (`sensor_agreement.csv`)

The north site has several identical sensors side by side. Taking two at a time, on the same day:
they put the day on opposite sides of 35 on 182 of 1,685 pair-days (11%), and on 182 of 752
(24%) when their average was 25 to 45. Their typical difference near the line was 3.7 µg/m³.

This applies most to the south site and the Breathe Accra sites, which have one sensor each;
the north label averages several sensors, so it is less noisy. It is also a lower bound on the
error against the true air, because sensors of the same make share the same biases.

## 5. Smaller points

- **Humidity** (`humidity.csv`): our sensors read 1.6 times CAMS on days at 70 to 80% humidity
  and 2.3 times at 80 to 90%. This fits low-cost sensors reading high in damp air
  (`data/README.md`), but humidity moves with the season, so this cannot separate the two. Only
  4 of the 48 test bad days fell outside Harmattan, so this is a limitation, not a cause of the 60%.
- **Gaps**: April to September 2025 is almost empty at both sites (`data/raw` file sizes).
- **Old versus new north sensors** could not be compared: they never reported on the same day.

## What it means

The data is not broken. It rebuilds exactly from the raw files, and an independent network
(Breathe Accra) saw the same cleaner test year (section 2). It is limited: near 35 the sensors
cannot reliably tell a bad day from a fine one (section 4), there are only two places, the model
only sees past PM2.5, and the test year was cleaner and had fewer bad days than the years before.

Every method read the same inputs: the site's own PM2.5 up to 18:00. Those inputs say a lot
when tomorrow is like today and almost nothing when it is not, so every learner, from a decision
tree to a neural network, ends up close to the rule "tomorrow = today". The ranking skill did not
change between validation and test (section 1); the mix of days did.

Three options, in the order we would try them. A lower warning line catches more at once, at
about one extra false alarm per extra catch on the folds; that trade-off is the user's choice.
More or better sensors per site would cut the noise near 35 that causes many misses. Inputs about
tomorrow, such as weather forecasts available at 18:00, are the only way to see sudden bad days,
but they are untested: tomorrow's archived CAMS added nothing (leakage demo L3).
