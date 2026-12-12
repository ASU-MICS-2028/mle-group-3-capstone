"""Shared paths and the project-wide random seed.

Every notebook, script, test and the app imports paths from here, so the
project runs the same way on every laptop.
"""
import os
import random
from pathlib import Path

import numpy as np

SEED = 42

ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
MODELS = ROOT / "models"
FIGURES = ROOT / "reports" / "figures"
DOCS = ROOT / "docs"

DAILY_PM25_FILE = DATA_PROCESSED / "daily_pm25.csv"
"""The cleaned table the Data lead's code writes and the app reads.

One row per sensor site per day, with these columns:
  site       text, the sensor site's name or id
  date       the calendar day (YYYY-MM-DD, Accra time)
  pm25_mean  that day's mean PM2.5 in µg/m³ (empty if too few readings)
"""
DAILY_COLUMNS = ("site", "date", "pm25_mean")

SITES_FILE = DATA_PROCESSED / "sites.csv"
"""One row per PM2.5 sensor: site, location id, latitude, longitude, co-location group."""


# --- The decision ------------------------------------------------------------
# Owned by the Problem lead. The reasoning behind each value is in
# docs/problem_framing.md; change a value there and here together.

CITY = "Accra"
TIMEZONE = "Africa/Accra"

PM25_THRESHOLD = 35.0
"""µg/m³. The label is 1 when the next day's 24-hour mean PM2.5 is ABOVE this.

The US EPA AQI (2024) puts 35.5 and above in "Unhealthy for Sensitive Groups"
(the "Moderate" band tops out at 35.4). Our approved proposal says "above 35".
"""
UNHEALTHY_PM25_THRESHOLD = PM25_THRESHOLD  # Older name used by src/eda.py; same value.

HORIZON_DAYS = 1
"""We predict the day after the day the prediction is made (an evening warning)."""

DECISION_HOUR = 18
"""Local hour on day D when the warning is issued (18:00). Confirmed by the Problem lead
on 1 Dec 2026 (#23; docs/problem_framing.md).

Features for day D may only use readings that start before this hour; the full-day
mean of day D is not known yet at decision time (docs/leakage_check.md).
"""

HARMATTAN_MONTHS = (11, 12, 1, 2)
"""November to February: the dry, dusty Harmattan season (Alli et al., 2021)."""

# --- Validation design ---------------------------------------------------------
# Owned by the Modelling lead. Seasons start on 1 September so each one holds a
# whole Harmattan (Nov-Feb). Every site shares the same cut-off dates.

VALIDATION_START = "2024-09-01"
"""First day of the validation season (2024/25). Training uses 2023/24 only."""

TEST_START = "2025-09-01"
"""First day of the test season (2025/26). Touched once, at the very end (M6)."""

RECALL_TARGET = 0.80
"""Share of unhealthy days the warning must catch, used to set the probability
threshold on validation folds (M6). Our judgement, agreed in #24: no standard fixes a
recall level for air-quality warnings; the US EPA judges warnings by detection rate and
false alarms together, published PM2.5 warning models reach 80% detection, and 0.80 is
what the naive rule reaches on our folds (docs/numbers_and_choices.md)."""

MIN_SITE_LABELLED_DAYS = 100
"""Sites with fewer labelled days than this are left out of modelling (sensor 4847
has about 10). Too few to learn from or to evaluate on."""

MIN_FOLD_POSITIVES = 10
"""Rolling folds whose test block has fewer unhealthy days are skipped: recall and
PR-AUC are undefined or meaningless with a handful of positives."""

WHO_24H_GUIDELINE = 15.0
"""µg/m³. WHO 2021 guideline for the 24-hour mean. Context only; not our label."""


# --- Fairness review (E2-E4) -------------------------------------------------
# Owned by the Ethics lead. Reasoning in docs/fairness.md.

FAIRNESS_MIN_POSITIVES = 10
"""A site or season with fewer unhealthy days than this in a split is flagged
"few positives": its recall rests on too few days to compare (same bar as
MIN_FOLD_POSITIVES)."""

FAIRNESS_RECALL_GAP = 0.20
"""A group whose recall is this far or more below the overall recall is flagged
"much worse recall" (E3, #18)."""

SITE_THRESHOLD_MIN_POSITIVES = 10
"""Per-site threshold mitigation (E3): a site needs at least this many unhealthy days
in the validation folds to get its own threshold; otherwise it keeps the shared one."""

COVERAGE_RADIUS_KM = 2.0
"""Distance within which we treat a sensor as "nearby" for the coverage map (E2).
An assumption for illustration, not a measured footprint; docs/fairness.md section 1
says why and how the picture changes with other radii."""

SEASON_EDGES = ("2023-09-01", VALIDATION_START, TEST_START, "2026-11-01")
"""Start of each season and the end of the last one, for the sensor-vs-CAMS check
(src/sensor_check.py). The middle two are the split dates above; the last edge is
the day after the last data (Oct 2026)."""

SEASON_LABELS = ("2023/24", "2024/25", "2025/26")
"""Names of the seasons between consecutive SEASON_EDGES."""


# --- Data acquisition and aggregation ----------------------------------------
# Owned by the Data lead. Source resources are selected from the openAFRICA
# catalog, then copied byte-for-byte into DATA_RAW.

PM25_VALUE_TYPE = "P2"
DAILY_MIN_HOURS = 18
"""A day's mean counts only with readings in 18 of 24 local hours (75%): the US EPA's
completeness rule for 24-hour PM2.5 averages (40 CFR Part 50, Appendix N)."""

PM25_MAX_VALID = 500.0
"""µg/m³. Readings above this are dropped as physically implausible for these sensors.

The Plantower PMS5003 used by sensors.AFRICA has an effective range of 0–500 µg/m³
(manufacturer datasheet). Every PM2.5 row in the raw archive comes from a PMS5003
(docs/datasheet.md section 3).
"""

MERGE_COLOCATED_SENSORS = True
"""If True, sensors at the same coordinates are averaged into one site per day.

Sensors 4827, 4829, 4831 (and, from late 2025, 4947, 4948, 4950) share coordinates
(5.651, -0.186); their hourly PM2.5 correlates at 0.996-0.999, so they are close to
copies of one location. Keeping them apart would count one place several times and
make any split by site leak. Proposed on the Roadmap (#35); set False to compare.
"""

QC_MAX_ZERO_SHARE = 0.5
QC_MIN_HOURLY_STD = 0.05
"""A sensor-day is treated as a stuck sensor when over half its readings are exactly
0 µg/m³, or its hourly means barely move (std < 0.05). Sensor 4831 read 0.0 for most
of Apr-Aug 2026; real Accra air never does."""

QC_SPIKE_RATIO = 4.0
QC_SPIKE_MIN_DIFF = 30.0
"""A sensor-day more than 4x AND 30 µg/m³ above the median of the other position that
day is treated as faulty. The two positions (~9 km apart) rise together in regional
episodes such as Harmattan; sensor 4831 read 145-339 in Sep 2026 while the other
position and CAMS read about 15."""

COLOCATED_MAX_ABS_DEV = 5.0
COLOCATED_MAX_REL_DEV = 0.30
"""With 3+ co-located sensors reporting, a sensor whose daily value is further than
max(5 µg/m³, 30% of the group median) from the median is treated as faulty that day."""

OPENAFRICA_DATASET_ID = "sensorsafrica-airquality-archive-accra"
OPENAFRICA_DATASET_URL = (
    "https://open.africa/dataset/sensorsafrica-airquality-archive-accra"
)
OPENAFRICA_API_URL = "https://open.africa/api/3/action/package_show"

# Selected recent 12-month range, including a complete Nov-Feb Harmattan season.
# The same sensors run Sep 2023 - Mar 2025 and Oct 2025 - Oct 2026 (Apr-Sep 2025
# files are empty or near-empty), giving three Harmattan seasons: 2023/24, 2024/25
# and 2025/26. One season cannot both train and test a seasonal model.
DEFAULT_START_MONTH = "2023-09"
DEFAULT_END_MONTH = "2026-10"

ACCRA_LATITUDE = 5.6037
ACCRA_LONGITUDE = -0.1870
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

OPENAQ_ARCHIVE_URL = "https://openaq-data-archive.s3.amazonaws.com/"
"""OpenAQ's public archive: one gzipped CSV per location and day, no key needed."""
BREATHE_ACCRA_LOCATION_IDS = tuple(range(3025580, 3025595))
"""The 15 Breathe Accra (Clarity) sites found next to Madina Zongo Junction, 3025587,
on 4 Dec 2026. Used only for the outside check in docs/breathe_accra_check.md."""
OPENAQ_RAW_DIR = DATA_RAW / "openaq"

EXOGENOUS_FILE = DATA_PROCESSED / "exogenous_daily.csv"
"""Per site and day: CAMS dust/PM2.5 and ERA5 weather, using only hours before
DECISION_HOUR on that day (see src/exogenous.py)."""


def set_seed(seed: int = SEED) -> None:
    """Fix every random number generator we use. Call at the top of each notebook.

    Models still need ``random_state=SEED`` passed explicitly.
    """
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
