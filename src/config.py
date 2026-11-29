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

# Data acquisition and aggregation settings. Source resources are selected from
# the openAFRICA catalog, then copied byte-for-byte into DATA_RAW.
TIMEZONE = "Africa/Accra"
PM25_VALUE_TYPE = "P2"
DAILY_MIN_HOURS = 18  # Provisional: 75% of local hours; confirm with the team.
UNHEALTHY_PM25_THRESHOLD = 35.0
HARMATTAN_MONTHS = (11, 12, 1, 2)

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
