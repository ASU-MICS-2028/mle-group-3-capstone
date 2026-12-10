"""Live data for the website: the air right now and the latest forecast at Breathe Accra sites.

Readings come from the OpenAQ API (v3, needs ``OPENAQ_API_KEY`` in ``.env`` or the
environment). They go through the same steps as the archive: ``src.data`` turns hourly
readings into daily rows with the same coverage rules, ``src.features`` builds the
eight inputs, and the saved model gives the chance.

Two things are reported per site:

* **Now:** the latest hourly PM2.5 reading. No model is involved.
* **Forecast:** the model's answer for the latest evening that passes the coverage
  rule. The live feed fills in late (today often has only a few hours), so this is
  usually a few days back. The rule is round 2's adopted C1 (at least
  ``LIVE_MIN_CUT_HOURS`` hours before 18:00, docs/experiment_protocol.md); it is not
  loosened further, because a mean from a handful of scattered hours is unlike the
  evenings the model was tested on.

The saved model was trained on two sensors.AFRICA sensors; #62 checked it, unchanged,
at these 15 sites (``reports/breathe_accra/``).

Run: ``python -m src.live`` (writes ``site/data/live.json``).
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

import pandas as pd

from src import config
from src.data import _prepare_readings, daily_aggregate
from src.explain import contributions
from src.predict import TODAY_COLUMN, TrainedModel, load_model

API = "https://api.openaq.org/v3"
LIVE_FILE = config.ROOT / "site" / "data" / "live.json"
LIVE_MIN_CUT_HOURS = 6
"""Hours of readings needed before 18:00 for a forecast: round 2's adopted C1 (#63)."""
HISTORY_DAYS = 12
"""Days of readings fetched: the 7-day inputs plus room for the feed's late days."""


def api_key() -> str | None:
    """The OpenAQ key from the environment, or from ``.env`` at the repo root."""
    key = os.environ.get("OPENAQ_API_KEY")
    env = config.ROOT / ".env"
    if not key and env.exists():
        for line in env.read_text().splitlines():
            if line.strip().startswith("OPENAQ_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    return key or None


def make_getter(key: str, pause: float = 0.35) -> Callable[[str], dict]:
    """A small GET helper for the OpenAQ API that stays under its rate limit."""
    import requests

    session = requests.Session()
    session.headers["X-API-Key"] = key

    def get(path: str) -> dict:
        for attempt in range(3):
            response = session.get(API + path, timeout=(10, 60))
            if response.status_code == 429 and attempt < 2:
                time.sleep(5 * (attempt + 1))
                continue
            response.raise_for_status()
            time.sleep(pause)
            return response.json()
        raise RuntimeError(f"OpenAQ kept refusing {path}")

    return get


def fetch(get: Callable[[str], dict], location_ids, now: datetime, days: int = HISTORY_DAYS):
    """Hourly PM2.5 in our raw-file columns, plus one metadata row per location."""
    start = (now - timedelta(days=days)).strftime("%Y-%m-%dT00:00:00Z")
    end = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    rows, places = [], []
    for loc in location_ids:
        info = get(f"/locations/{loc}")["results"][0]
        sensor = next((s for s in info.get("sensors", []) if s["parameter"]["name"] == "pm25"), None)
        lat, lon = info["coordinates"]["latitude"], info["coordinates"]["longitude"]
        places.append({"id": f"openaq-{loc}", "name": info["name"].strip(), "lat": lat, "lon": lon})
        if sensor is None:
            continue
        hours = get(f"/sensors/{sensor['id']}/hours?datetime_from={start}&datetime_to={end}&limit=1000")
        for h in hours.get("results", []):
            rows.append({
                "sensor_id": f"openaq-{loc}", "location": info["name"].strip(), "lat": lat, "lon": lon,
                "timestamp": h["period"]["datetimeFrom"]["utc"], "value_type": config.PM25_VALUE_TYPE,
                "value": h["value"],
            })
    raw = pd.DataFrame(rows, columns=["sensor_id", "location", "lat", "lon", "timestamp", "value_type", "value"])
    return raw, pd.DataFrame(places)


def latest_evening(now: datetime) -> pd.Timestamp:
    """The newest evening whose 18:00 decision time has passed, in Accra time."""
    local = pd.Timestamp(now).tz_convert(config.TIMEZONE)
    day = local.normalize().tz_localize(None)
    return day if local.hour >= config.DECISION_HOUR else day - pd.Timedelta(days=1)


def build(raw: pd.DataFrame, places: pd.DataFrame, model: TrainedModel, now: datetime,
          min_cut_hours: int = LIVE_MIN_CUT_HOURS) -> dict:
    """Everything the live page shows, as JSON-ready data."""
    readings = _prepare_readings(raw, "openaq api")
    daily = daily_aggregate(readings, min_cut_hours=min_cut_hours) if len(readings) else readings
    newest = latest_evening(now)
    feats = model.make_features(daily) if len(daily) else pd.DataFrame()
    sites = []
    for place in places.itertuples():
        site = {"id": place.id, "name": place.name, "lat": place.lat, "lon": place.lon,
                "now": None, "now_at": None, "forecast": None}
        mine = readings.loc[readings["site"] == place.id]
        if len(mine):
            last = mine.sort_values("timestamp").iloc[-1]
            site["now"] = round(float(last["pm25"]), 1)
            site["now_at"] = last["timestamp"].tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
            today_local = pd.Timestamp(now).tz_convert(config.TIMEZONE).date()
            site["hours_today"] = int(mine.loc[mine["date"] == today_local, "hour"].nunique())
        if len(feats):
            f = feats.loc[(feats["site"] == place.id) & (pd.to_datetime(feats["date"]) <= newest)].copy()
            d = daily.loc[daily["site"] == place.id].set_index(pd.to_datetime(daily.loc[daily["site"] == place.id, "date"]))
            f["today"] = [d[TODAY_COLUMN].get(pd.Timestamp(x)) for x in f["date"]]
            f = f.loc[f["today"].notna()].sort_values("date")
            if len(f):
                row = f.iloc[[-1]]
                p = float(model.pipeline.predict_proba(row[model.features])[:, 1][0])
                split = contributions(model.pipeline, row[model.features])
                day = pd.Timestamp(row["date"].iloc[0])
                site["forecast"] = {
                    "d": day.strftime("%Y-%m-%d"),
                    "for": (day + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
                    "today": round(float(row["today"].iloc[0]), 1),
                    "p": round(p, 4), "warn": bool(p >= model.threshold),
                    "x": [None if pd.isna(v) else round(float(v), 2) for v in row[model.features].iloc[0]],
                    "c": None if split is None else [round(float(v), 3) for v in split[0].iloc[0]],
                }
        sites.append(site)
    sites.sort(key=lambda s: -(s["now"] if s["now"] is not None else -1))
    return {
        "generated_at": pd.Timestamp(now).tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ"),
        "latest_evening": newest.strftime("%Y-%m-%d"),
        "min_cut_hours": min_cut_hours,
        "source": "OpenAQ API v3, Breathe Accra (Clarity) sensors",
        "features": list(model.features),
        "threshold": model.threshold,
        "sites": sites,
    }


OUTSIDE_CHECK_FILE = config.ROOT / "reports" / "breathe_accra" / "step2_ci.csv"


def outside_check() -> dict | None:
    """The model's recall and precision at these 15 sites, from #62's outside check."""
    if not OUTSIDE_CHECK_FILE.exists():
        return None
    ci = pd.read_csv(OUTSIDE_CHECK_FILE)
    ci = ci.loc[ci["method"] == "model"].set_index("metric")
    return {m: {"est": round(float(ci.loc[m, "estimate"]), 3), "low": round(float(ci.loc[m, "ci_low"]), 3),
                "high": round(float(ci.loc[m, "ci_high"]), 3)} for m in ("recall", "precision") if m in ci.index}


def write(path: Path = LIVE_FILE, now: datetime | None = None) -> Path:
    key = api_key()
    if not key:
        raise SystemExit("No OPENAQ_API_KEY in the environment or .env, so no live data.")
    model = load_model()
    if model is None:
        raise SystemExit("No saved model in models/. Run scripts/train_final.py first.")
    now = now or datetime.now(timezone.utc)
    raw, places = fetch(make_getter(key), config.BREATHE_ACCRA_LOCATION_IDS, now)
    data = build(raw, places, model, now)
    data["checked"] = outside_check()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n")
    return path


if __name__ == "__main__":
    print(f"Wrote {write()}")
