# Datasheet for the AirWatch Accra dataset (E1)

Owner: Kobina (Ethics & documentation lead) · Fact check: Clifford (Data lead) · Reviewer: Eric ·
Issue: #16 · Status: **draft skeleton**

> Follows the question set of Gebru et al., "Datasheets for Datasets" (2021): motivation,
> composition, collection, preprocessing, uses, distribution, maintenance.
> Facts are filled in from the pipeline and cite the file that holds them. Every
> `[YOUR WORDS: …]` must be written by Kobina in his own voice. Items marked **CHECK (Clifford)**
> need the Data lead to confirm against the downloaded files, which are not in the repository.

**The dataset in one line.** One row per sensor site per day in Greater Accra, September 2023 to
October 2026: the day's mean PM2.5 from sensors.AFRICA low-cost sensors, decision-time PM2.5
summaries up to 18:00, quality flags, and CAMS/ERA5 weather drivers. Built by
`scripts/build_data.py` and `scripts/download_exogenous.py` into `data/processed/`.

## 1. Motivation

| Question | Answer |
|---|---|
| For what purpose was the dataset created? | To train and evaluate a next-day warning of unhealthy PM2.5 for schools in Accra (`README.md`). Right now, there isn't a free, neighbourhood-level next-day air quality warning for Accra: the EPA posts current readings, not tomorrow's forecast (Ghana Air Quality Portal checked by Kobina, 5 Dec 2026: no next-day forecast). Our dataset tries to fill that gap so schools can plan ahead. |
| Who created it? | ICS553 Group 3, Ashesi University, Fall 2026. Pipeline by Clifford (#38) and Mubarak (#39). The underlying readings are from sensors.AFRICA. |
| Who funded it? | No funding. The source sensors are run by sensors.AFRICA. **CHECK (Clifford):** who funds and hosts the Accra sensors, from the openAFRICA page. |

## 2. Composition

**What an instance is.** One site-day: a sensor position on one local calendar day
(`Africa/Accra`). The shared columns are in `src/config.py` (`DAILY_COLUMNS`: `site`, `date`,
`pm25_mean`); `src/data.py` adds the rest, listed in `data/README.md`:
`site`, `date`, `pm25_mean`, `n_readings`, `n_hours`, decision-time columns (`pm25_to_cutoff`,
`pm25_last6h`, `pm25_peak_hour`, `n_hours_to_cutoff`), `n_sensors`, `n_flagged` and `qc_flag`.
A second table, `sites.csv`, lists every sensor with its location id, coordinates and
co-location group.

**Sites.** The archive holds many sensor ids, but they sit at few places:

| Site (position name) | Sensors | Months with PM2.5 data | Used for modelling? |
|---|---|---|---|
| `5.651_-0.186` | 4827, 4829, 4831; also 4906–4920 (even ids, Dec 2024 – May 2025) and 4947, 4948, 4950, 4951 (Dec 2025 – Jan 2026) | Sep 2023 – Oct 2026 (4827 to Jun 2026) | Yes, merged into one site |
| `5.568_-0.206` | 4833 | Sep 2023 – Oct 2026 | Yes |
| `5.551_-0.200` (about 2 km from 4833) | 4847 | Feb 2024 – Jan 2025, 155 days with data | No: on the 155 days with any reading it reported a median of 11 hours, so only 10 days reached the 18-hour rule (`data/processed/daily_pm25.csv`), under `config.MIN_SITE_LABELLED_DAYS` (100) |
| not in `sites.csv` | 4946 (7 PM2.5 rows), 4949 (none) | Dec 2025 – Jan 2026 at most | No |

Source: `reports/data_completeness.csv` (`scripts/assess_data.py`); positions from
`data/processed/sites.csv` (`scripts/build_data.py`). So the archive has only **three** positions in
three years, and only two have enough data to model. These sensor ids have rows but **no** PM2.5 (P2)
readings: 4828, 4832, 4834, 4848, 4907, 4909, 4913, 4915, 4917, 4919, 4921 and 4949; **CHECK (Clifford):** say what they measure
(probably temperature/humidity).

The two modelled positions are about 9.5 km apart (straight-line distance between the two
coordinates; `docs/fairness.md`).

**Labels.** The label is derived, not collected: 1 if the next day's 24-hour mean PM2.5 at the
site is above `config.PM25_THRESHOLD` (35 µg/m³), built by `src/labels.py` (#40). Class balance
per season (from `reports/split_summary.csv`, #40):

| Season | Labelled site-days | Unhealthy next days |
|---|---|---|
| Train 2023/24 | 621 | 165 (27%) |
| Validation 2024/25 | 379 | 133 (35%) |
| Test 2025/26 | 562 | 52 (9%) |

There were far fewer bad air days in the 2025/26 season, and the CAMS model suggests the air was
cleaner: its Harmattan average at 5.568_-0.206 dropped from 33.5 to 23.8 to 14.1 µg/m³ over the
three seasons (`reports/sensor_vs_cams.csv`). At the same time, the two active sensors drifted
apart in how high they read compared to CAMS (see `docs/fairness.md` §2.1).

**Missing data.** Measured in `reports/data_completeness.csv` (share of days with at least one
PM2.5 reading, before fault checks):
- **April–September 2025:** archive files are empty or near-empty (3% of days or less); July 2025
  has no file. The daily table has no usable data for these months, so the 2025 dry-to-wet
  transition is missing entirely.
- **Part months:** Sep 2023 (data starts 13 Sep), Feb–Mar 2024 (4833 at 45% and 52%), Mar 2025
  (61%), Oct 2025 (4827 at 29%), Jun 2026 (the merged site's sensors at 17%), Aug 2026 (4833 at 45%).
- **Sensor faults removed by the fault checks (#39):** 4829 read mostly zero for most of
  Dec 2024 – Mar 2025 and parts of 2026; 4831 for Apr–Oct 2026; 4831 also read 145–339 µg/m³ in
  Sep 2026 while the other position read about 15 (`data/README.md`). Because of the co-located
  sensors, the merged site usually still has a value on those days.
- Days with fewer than `config.DAILY_MIN_HOURS` (18) hours of readings get an empty mean.

**Personal or sensitive data.** None. Rows describe air at a sensor, not people. See
`docs/regulatory.md` §2 (E5, #45) for the Data Protection Act reasoning and the caveat about
sensor host locations.

**Is it a sample?** Yes: two fixed positions stand in for a city of several million. They were
placed by sensors.AFRICA, not chosen to represent Accra. Coverage gaps are analysed in
`docs/fairness.md` §1 (E2). Across three years of data, sensors were only ever placed at three known spots, and we only use
two of them (about 9.5 km apart). That means the dataset only really tells us about the air right
around those two spots; anyone living far away gets nothing from it.

## 3. Collection process

- **Instrument.** Low-cost optical particle sensors. `config.PM25_MAX_VALID` records the
  Plantower PMS5003 (effective range 0–500 µg/m³). **CHECK (Clifford):** confirm the model for every
  sensor id from the archive or sensors.AFRICA documentation.
- **Sampling.** Readings every few minutes (about 2,200 PM2.5 rows per sensor per day in full
  months, `reports/data_completeness.csv`). **CHECK (Clifford):** the nominal interval.
- **Time frame.** Readings September 2023 – October 2026 (`config.DEFAULT_START_MONTH`,
  `DEFAULT_END_MONTH`). Three Harmattan seasons: 2023/24, 2024/25, 2025/26.
- **Who collected it.** sensors.AFRICA (Code for Africa). We downloaded the monthly archive files
  from openAFRICA with `scripts/download_data.py`; files in `data/raw/` are kept byte-for-byte.
- **Weather and drivers.** Open-Meteo: ERA5 reanalysis (humidity, temperature, dew point, rain,
  wind) and CAMS (PM2.5, dust, aerosol optical depth), hourly at each sensor position, averaged over
  hours before 18:00 (`src/exogenous.py`).
- **Consent / ethics review.** Not needed: no people are recorded (`data/README.md`).

### Accuracy of the sensors (humidity)
Low-cost optical sensors count particles by light scattering; in humid air particles absorb
water and grow, so the sensor over-reads. Evidence we have:
- Accra-specific: Raheja et al. (2023) compared low-cost sensors with reference monitors in Accra
  and developed correction factors (see `reports/report/references.bib`, entry
  `raheja2023accra`, #46). From the abstract: three sensor brands (QuantAQ
  Modulair-PM, PurpleAir PA-II, Clarity Node-S) were co-located with a reference-grade Teledyne
  monitor in Accra. All were strongly correlated with the reference but "biased high for ambient
  mixture of sources found in Accra"; mean absolute error was 3.04, 4.54 and 13.68 µg/m³. A Gaussian
  Mixture Regression correction was applied to a 17-sensor Clarity network (2018–2021), giving a
  network daily mean of 23.4 µg/m³. The abstract does not say how humidity affected the sensors.
- US-wide: raw PurpleAir sensors (which use the same Plantower sensor family) over-read by about
  40%, and a correction with a humidity term reduced the bias (Barkjohn et al., 2021).
- Our own data: on the Roadmap (#35, 29 Nov) the Modelling lead found the sensor reads about 2.3×
  the CAMS model in Sep–Nov, readings rise with humidity, and applying the US EPA correction would
  cut unhealthy days from about 20% to 0.7%. The sensor-to-CAMS part is now reproducible:
  `reports/sensor_vs_cams.csv` (`scripts/sensor_vs_cams.py`) gives a ratio of mean sensor PM2.5 to
  mean CAMS PM2.5 between 2.2 and 3.0 in Sep–Nov at the start of each season, at both sites in all
  three seasons. The sensor value is the full-day mean and the CAMS value the mean of the hours
  before 18:00 (`src/exogenous.py`); matching the hours barely changes the ratio. **CHECK
  (Mubarak):** the humidity link and the US EPA correction (20% → 0.7%) still have no script in the
  repo; quote them only once they do.

So our label means "the sensor's 24-hour mean is above 35", not "the air breached the national
standard" (`docs/regulatory.md` §3.2).

### Check against the US Embassy reference monitor (required by the brief)
**Not done yet.** The brief asks for a comparison with the US Embassy reference monitor in Accra.
Plan (Clifford + Kobina):
1. Download the US Embassy Accra hourly PM2.5 for the same period (AirNow / State Department
   archive). **CHECK:** source URL and licence.
2. Daily-average both on Accra local days with the same 18-hour rule.
3. Report the correlation, mean bias and the share of days both call "above 35" (`scripts/` +
   a figure in `reports/figures/`).
[TODO (Kobina): waiting on Clifford's check in issue #58 before filling this in.]

## 4. Preprocessing, cleaning, labelling

All in code (`src/data.py`, `scripts/build_data.py`); raw files are never edited.
1. Keep PM2.5 (`value_type` P2) only; drop negative, non-numeric and non-finite values and readings
   above 500 µg/m³ (`config.PM25_MAX_VALID`).
2. Convert timestamps to `Africa/Accra`; group by sensor and local day.
3. A day counts only if readings cover at least 18 distinct hours (`config.DAILY_MIN_HOURS`,
   provisional).
4. Fault checks per sensor-day, recorded in `qc_flag`: `stuck_zero`, `flatline`, `spike`
   (thresholds in `src/config.py`, `QC_*`).
5. Merge co-located sensors into one site by position; with 3+ sensors, drop a sensor more than
   max(5 µg/m³, 30%) from the group median that day (`COLOCATED_*`).
6. Decision-time columns use only hours starting before `config.DECISION_HOUR` (18:00, confirmed on #23).
7. Labels are made later by `src/labels.py` (#40), matching each day with the next calendar day.

Is the raw data saved? Yes, in `data/raw/` on members' machines. Not committed (about 2 GB).
Re-downloadable with `scripts/download_data.py`, or by browser since openAFRICA added a bot check
on 1 Dec 2026 (README, "Reproduce end to end"). The processed files in `data/processed/` are
committed.

## 5. Uses

- **Intended:** training and evaluating a next-day warning model for the two sensor positions;
  teaching (ICS553).
- **Should not be used for:**
  - judging compliance with GS 1236:2019 or any legal limit (uncorrected low-cost sensors);
  - describing air quality in parts of Accra far from the two positions;
  - health or exposure studies of individuals;
  - studying long-term health effects.
- **Risks to people:** If a neighbourhood doesn't get a warning, that doesn't mean the air is
  clean; it probably just means there's no sensor nearby.

## 6. Distribution

- Raw files are **not redistributed**: `data/raw/` is git-ignored; anyone can rebuild them from
  the sources with the scripts. Derived site-day values **are** in the repo
  (`reports/test_predictions.csv`, and the built daily files once committed, #35), so the
  attribution below applies to the repo too.
- Source licences: sensors.AFRICA archive CC BY (`data/README.md`; version **CHECK (Clifford)**);
  Open-Meteo data CC BY 4.0; CAMS and ERA5 under the Copernicus licence. What attribution we owe
  is in `docs/regulatory.md` §4.

## 7. Maintenance

- **Maintainer:** Group 3 until the end of the course (Dec 2026); after that, unmaintained.
  If you have questions about the data, open an issue on the GitHub issues page
  (https://github.com/ASU-MICS-2028/mle-group-3-capstone/issues).
- **Updates:** the archive keeps growing; re-running the scripts with a later
  `--end-month` extends it. Results in `reports/` are tied to Sep 2023 – Oct 2026.
- **Errata:** changes to cleaning rules are recorded in `data/README.md` and the PR history.

---

## AI-use declaration

Claude Code wrote the analysis code, drafted the document skeletons, checked the figures in the repository, and put my text into the files, correcting figures and spelling. I gathered the evidence points, and Gemini wrote the prose text based on my notes. I reviewed and edited everything before committing. No private or personal data were uploaded to any AI tool.
