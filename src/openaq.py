"""Breathe Accra readings from OpenAQ's public archive, in our raw-file columns.

The archive (``config.OPENAQ_ARCHIVE_URL``) holds one gzipped CSV per location and
day under ``records/csv.gz/locationid=<id>/year=<yyyy>/month=<mm>/``. It needs no key.
Files are saved byte for byte and never edited, like ``data/raw``.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import pandas as pd

from src import config

PREFIX = "records/csv.gz/locationid={}/"


def list_keys(location_id: int, session, url: str = config.OPENAQ_ARCHIVE_URL) -> list[str]:
    """Every archive file for one location, following S3's page tokens."""
    keys, token = [], None
    while True:
        params = {"list-type": "2", "prefix": PREFIX.format(location_id)}
        if token:
            params["continuation-token"] = token
        response = session.get(url, params=params, timeout=(10, 60))
        response.raise_for_status()
        keys += re.findall(r"<Key>([^<]+)</Key>", response.text)
        match = re.search(r"<NextContinuationToken>([^<]+)</NextContinuationToken>", response.text)
        if not match:
            return keys
        token = match.group(1)


def local_path(key: str, out_dir: Path) -> Path:
    """Where an archive file is saved: ``<out_dir>/<location id>/<file name>``."""
    location_id = re.search(r"locationid=(\d+)/", key).group(1)
    return Path(out_dir) / location_id / key.rsplit("/", 1)[-1]


def download(key: str, out_dir: Path, session, url: str = config.OPENAQ_ARCHIVE_URL) -> bool:
    """Save one archive file unless it is already there. Returns True if it was fetched."""
    path = local_path(key, out_dir)
    if path.exists():
        return False
    response = session.get(url + key, timeout=(10, 60))
    response.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_bytes(response.content)
    tmp.replace(path)  # never leave a half-written file under the final name
    return True


def to_raw_columns(paths: Iterable[str | Path]) -> pd.DataFrame:
    """Read archive files into the columns ``src.data`` expects of a raw file.

    Only PM2.5 rows are kept, labelled ``P2`` like sensors.AFRICA's. Each OpenAQ
    location becomes one ``sensor_id``.
    """
    rows = pd.concat([pd.read_csv(p) for p in paths], ignore_index=True)
    rows = rows.loc[rows["parameter"] == "pm25"]
    return pd.DataFrame(
        {
            "sensor_id": "openaq-" + rows["location_id"].astype(str),
            "location": rows["location"],
            "lat": rows["lat"],
            "lon": rows["lon"],
            "timestamp": rows["datetime"],
            "value_type": config.PM25_VALUE_TYPE,
            "value": rows["value"],
        }
    ).reset_index(drop=True)
