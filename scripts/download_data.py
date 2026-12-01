"""Download selected monthly sensors.AFRICA files without changing their contents."""

from __future__ import annotations

import argparse
import calendar
import re
import sys
import time
from datetime import date
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config

MONTHS = {name: number for number, name in enumerate(calendar.month_name) if name}
RESOURCE_RE = re.compile(r"^([A-Za-z]+) (\d{4}) Sensor Data Archive$")


def month_key(value: str) -> date:
    """Parse YYYY-MM for inclusive month range selection."""
    if not re.fullmatch(r"\d{4}-\d{2}", value):
        raise argparse.ArgumentTypeError("month must use YYYY-MM format")
    try:
        return date.fromisoformat(f"{value}-01")
    except ValueError as error:
        raise argparse.ArgumentTypeError("month must use YYYY-MM format") from error


def resource_month(resource: dict) -> date | None:
    match = RESOURCE_RE.match(resource.get("name") or "")
    if not match or match.group(1) not in MONTHS:
        return None
    return date(int(match.group(2)), MONTHS[match.group(1)], 1)


def get_resources(session: requests.Session) -> list[dict]:
    response = session.get(
        config.OPENAFRICA_API_URL,
        params={"id": config.OPENAFRICA_DATASET_ID},
        timeout=(10, 60),
    )
    response.raise_for_status()
    payload = response.json()
    if not payload.get("success"):
        raise RuntimeError("OpenAFRICA did not return the dataset catalog")
    return payload["result"].get("resources", [])


class EmptySourceError(ValueError):
    """The catalogue lists a month, but its file has no content."""


def download_resource(
    session: requests.Session,
    resource: dict,
    destination: Path,
    force: bool = False,
    attempts: int = 4,
    backoff_seconds: float = 15.0,
) -> str:
    """Save one source resource atomically and return its download status.

    The openAFRICA server sometimes drops long downloads, so network errors are
    retried ``attempts`` times with a growing pause. An empty file is not retried.
    """
    for attempt in range(1, attempts + 1):
        try:
            return _download_once(session, resource, destination, force)
        except (requests.ConnectionError, requests.Timeout) as error:
            if attempt == attempts:
                raise
            wait = backoff_seconds * attempt
            print(f"{resource.get('name')}: {type(error).__name__}, retry {attempt}/"
                  f"{attempts - 1} in {wait:.0f}s")
            time.sleep(wait)
    raise AssertionError("unreachable")


def _download_once(
    session: requests.Session, resource: dict, destination: Path, force: bool
) -> str:
    if destination.exists() and not force:
        return "skipped (already exists)"
    url = resource.get("url")
    if not url:
        raise ValueError(f"Resource {resource.get('name')} has no download URL")
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    try:
        with session.get(url, stream=True, timeout=(10, 120)) as response:
            response.raise_for_status()
            with temporary.open("wb") as output:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        output.write(chunk)
        if temporary.stat().st_size == 0:
            raise EmptySourceError(f"Downloaded an empty file for {resource.get('name')}")
        temporary.replace(destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return "downloaded"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--start-month", type=month_key, default=month_key(config.DEFAULT_START_MONTH)
    )
    parser.add_argument("--end-month", type=month_key, default=month_key(config.DEFAULT_END_MONTH))
    parser.add_argument("--force", action="store_true", help="replace already downloaded files")
    args = parser.parse_args()
    start, end = args.start_month, args.end_month
    if start > end:
        parser.error("--start-month must not be after --end-month")

    with requests.Session() as session:
        resources = get_resources(session)
        selected = [
            (resource_month(resource), resource)
            for resource in resources
            if resource_month(resource) is not None
        ]
        selected = sorted(
            ((month, resource) for month, resource in selected if start <= month <= end),
            key=lambda item: item[0],
        )
        if not selected:
            raise RuntimeError("No monthly resources match the requested range")
        expected = start
        for month, _ in selected:
            if month != expected:
                print(f"Catalog gap before {month:%Y-%m} (expected {expected:%Y-%m})")
            expected = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
        if expected <= end:
            print(f"Catalog gap after {expected:%Y-%m} through requested end {end:%Y-%m}")
        for month, resource in selected:
            destination = config.DATA_RAW / f"{month:%Y-%m}_sensor_data_archive.csv"
            try:
                status = download_resource(session, resource, destination, force=args.force)
            except EmptySourceError:
                # Some archive months (e.g. Apr-Sep 2025) are published but empty;
                # record the gap and keep going rather than abort the whole range.
                print(f"{month:%Y-%m}: skipped (source file is empty)")
                continue
            print(f"{month:%Y-%m}: {status} -> {destination.relative_to(config.ROOT)}")


if __name__ == "__main__":
    main()
