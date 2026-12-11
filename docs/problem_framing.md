# Problem framing — AirWatch Accra

Owner: Eric (Problem lead) · Reviewer: Kobina · Status: **final**

## 1. The decision in one sentence

Each evening at 18:00, a school head decides whether tomorrow's outdoor activities (PE, sport,
assemblies) go ahead or move indoors, using the sensor nearest the school.

## 2. The decision-maker

| Question | Answer |
|---|---|
| Who decides? | The school head is the primary user. A district environmental health officer can use the same forecast to advise several schools. |
| When do they decide? | 18:00 on the day before. Late enough that most of the day's readings are in, early enough to tell staff and parents before the next morning. |
| What action can they take? | Move PE, sport and assemblies indoors; let parents of children with asthma know. |
| What do they do today, without our tool? | Nothing turns today's readings into a call for tomorrow at their school. At best they look at the sky or at today's readings on a public map. |
| What happens if they do nothing? | Outdoor activities go ahead whatever the air, so on bad days children, including those with asthma, exercise in unhealthy air. |

## 3. Why it matters here

- Air pollution caused about 1.1 million deaths across Africa in 2019 (697,000 household,
  394,000 ambient) [1].
- In 2019, illness and death from air pollution cost Ghana an estimated $1.63 billion,
  0.95% of GDP [1].
- In Accra, mean PM2.5 was 89 µg/m³ in the Harmattan season (November–February) against
  23 µg/m³ in the rest of the year, and annual levels remain two to four times the WHO
  guideline [2].
- The WHO guideline for the 24-hour mean is 15 µg/m³ [3].

A head can only change tomorrow's timetable if they know the evening before; a reading taken
during the day comes too late. Children breathing hard during sport, and especially those with
asthma, benefit most, and the action asked of the school is cheap: the same lesson indoors.

## 4. The ML task

| Item | Definition |
|---|---|
| Type | Supervised binary classification |
| Unit of prediction | One sensor site on one day (a "site-day") |
| Label | 1 if the site's 24-hour mean PM2.5 on day D+1 is above `PM25_THRESHOLD` (35 µg/m³, in `src/config.py`); otherwise 0 |
| Prediction made | Evening of day D |
| Information allowed | Only data available by the cut-off on day D: PM2.5 history and weather up to then |
| Main metric | Recall on the positive class, with precision kept above an agreed floor (section 6) |

The head's action is yes or no, so we predict a yes/no label and a chance, not a level. It is
supervised because every past day has a known answer: the next day's measured mean.

### Decided: the exact threshold

**Decided on 1 Dec 2026 (#23): keep 35 µg/m³, not 35.4.**

The US EPA's 2024 index puts 35.5 µg/m³ and above in "Unhealthy for Sensitive Groups"; the
"Moderate" band ends at 35.4 [4]. Our proposal says "above 35", so a day at 35.2 counts as
unhealthy for us but "Moderate" on the EPA scale. The WHO daily guideline (15 µg/m³) is much
stricter [3].

We kept 35 because it is Ghana's own 24-hour limit (GS 1236:2019), which a Ghanaian user and
regulator recognise; the 0.4 difference from the EPA band changes very few days. We did not use
the WHO's 15: 87% of our site-days were above it, so a warning would fire almost every day.

### Decided: the daily cut-off time

**Decided on 1 Dec 2026 (#23): 18:00 local time on day D.**

The app predicts at 18:00 on day D. Readings from 18:00 onwards are never used for that
forecast; the "today" features are computed from the hours before 18:00 (`config.DECISION_HOUR`).

## 5. What a wrong answer costs

| Model says | What really happens | Name | Consequence for the user |
|---|---|---|---|
| "Warning" | Air was unhealthy | True positive | Activities move indoors and exposure is avoided. |
| "Likely safe" | Air was unhealthy | **False negative (missed bad day)** | Children exercise outdoors in unhealthy air; those with asthma are harmed most. |
| "Warning" | Air was fine | False positive (false alarm) | A day of outdoor activity is lost for nothing. If it happens often, heads stop trusting the warning. |
| "Likely safe" | Air was fine | True negative | A normal school day. |

A missed bad day is worse: it harms children's health, while a false alarm costs some outdoor
time. We ranked the errors but did not put a number on the ratio, because that is the user's
judgement and we did not interview a head. For scale: on the validation folds, moving recall
from 0.80 to 0.90 costs 17 more false alarms for 17 more catches, about one false alarm per extra
catch (`reports/experiments/d3_recall_targets.csv`).

## 6. Target to agree with the Modelling lead

To be agreed with Mubarak before model selection (Week 12–13):

- Minimum recall: 0.80 on the validation folds (`config.RECALL_TARGET`), matching the naive rule there.
  Why 0.80: no published standard fixes a recall level for air-quality warnings, so this is our
  judgement. The U.S. EPA judges warning programmes by probability of detection (recall) together
  with the false-alarm rate, and warns that frequent false alarms make people ignore warnings
  (source 5). A recent review reports a PM2.5 warning model in Seoul that kept detection at 80%
  while cutting false alarms from 46% to 21% (source 6), so 80% is a level published warning
  models reach.
- Lowest acceptable precision: no formal floor was set. At recall 0.80 the folds gave precision 0.78 (`reports/final_threshold.json`), which we judged usable.
- How the warning threshold on the model's probability will be chosen: on the validation
  folds only, never on the test set.

## 7. Scope

In scope:
- Sensor sites in Greater Accra with enough data (the Data lead's completeness check decides).
- Next-day prediction only.

Out of scope:
- Forecasting more than one day ahead.
- Neighbourhoods with no sensor (to be listed by the Ethics lead as a limitation).
- Replacing official Ghana EPA alerts: the tool is advice only.
- Stretch goal only: testing the Accra model on Lagos.

## 8. User conversation (task P3)

We did not speak to a teacher or school head. The 18:00 timing, the wording of the advice and
the recall target are the team's judgement. The report lists this as a limitation, and talking to
school heads is the first piece of future work.

## Sources

1. S. Fisher *et al.*, "Air pollution and development in Africa: impacts on health, the economy,
   and human capital," *Lancet Planetary Health*, vol. 5, no. 10, pp. e681–e688, 2021.
2. A. S. Alli *et al.*, "Spatial-temporal patterns of ambient fine particulate matter (PM2.5) and
   black carbon (BC) pollution in Accra," *Environmental Research Letters*, vol. 16, no. 7,
   074013, 2021.
3. World Health Organization, *WHO global air quality guidelines*, 2021 (PM2.5: 15 µg/m³ 24-hour,
   5 µg/m³ annual).
4. US EPA, "Final updates to the Air Quality Index for particle pollution: fact sheet," Feb. 2024.
   https://www.epa.gov/system/files/documents/2024-02/pm-naaqs-air-quality-index-fact-sheet.pdf
5. U.S. Environmental Protection Agency, *Guidelines for Developing an Air Quality (Ozone and
   PM2.5) Forecasting Program*, EPA-456/R-03-002, June 2003.
   https://www.airnow.gov/sites/default/files/2020-06/aq-forecasting-guidance-1016.pdf
6. J. Xi and S. Chen, "Evaluating AI-based PM2.5 forecasts: from concentration accuracy to
   pollution warnings and operational applications: a critical review," *Processes*, vol. 14,
   no. 23, art. 3751, 2026. doi:10.3390/pr14233751
