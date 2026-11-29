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

HARMATTAN_MONTHS = (11, 12, 1, 2)
"""November to February: the dry, dusty Harmattan season (Alli et al., 2021)."""

WHO_24H_GUIDELINE = 15.0
"""µg/m³. WHO 2021 guideline for the 24-hour mean. Context only; not our label."""


# --- Data acquisition and aggregation ----------------------------------------
# Owned by the Data lead. Source resources are selected from the openAFRICA
# catalog, then copied byte-for-byte into DATA_RAW.

PM25_VALUE_TYPE = "P2"
DAILY_MIN_HOURS = 18  # Provisional: 75% of local hours; confirm with the team.

PM25_MAX_VALID = 500.0
"""µg/m³. Readings above this are dropped as physically implausible for these sensors.

The Plantower PMS5003 used by sensors.AFRICA has an effective range of 0–500 µg/m³
(manufacturer datasheet). Provisional; confirm with the team and record it in the
datasheet (E1).
"""

MERGE_COLOCATED_SENSORS = False
"""If True, sensors at the same coordinates are averaged into one site per day.

In the 2023-09 to 2024-08 slice, sensors 4827, 4829 and 4831 share coordinates
(5.651, -0.186) and their hourly PM2.5 correlates at 0.996-0.999, so they are close
to copies of one location. Team decision pending; see docs/leakage_check.md.
"""

OPENAFRICA_DATASET_ID = "sensorsafrica-airquality-archive-accra"
OPENAFRICA_DATASET_URL = (
    "https://open.africa/dataset/sensorsafrica-airquality-archive-accra"
)
OPENAFRICA_API_URL = "https://open.africa/api/3/action/package_show"

# Selected recent 12-month range, including a complete Nov-Feb Harmattan season.
DEFAULT_START_MONTH = "2023-09"
DEFAULT_END_MONTH = "2024-08"

ACCRA_LATITUDE = 5.6037
ACCRA_LONGITUDE = -0.1870
OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"


def set_seed(seed: int = SEED) -> None:
    """Fix every random number generator we use. Call at the top of each notebook.

    Models still need ``random_state=SEED`` passed explicitly.
    """
    random.seed(seed)
    np.random.seed(seed)
    os.environ["PYTHONHASHSEED"] = str(seed)
