"""src.live: the live page's data, built from a fake OpenAQ feed (no network, no key)."""
from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from src.live import build, fetch, latest_evening
from src.predict import load_model

NOW = datetime(2026, 12, 9, 20, 0, tzinfo=timezone.utc)  # Accra is UTC+0, so 20:00 local


@pytest.fixture(scope="module")
def model():
    m = load_model()
    if m is None:
        pytest.skip("no saved model")
    return m


def vary(t):
    return 25.0 + (t.hour % 7) * 1.5  # varies hour to hour, so the stuck-sensor check passes


def fake_get(hours_by_day, value=vary):
    """An OpenAQ stand-in: one location; ``hours_by_day[date]`` lists the local hours with a reading."""
    def get(path):
        if path.startswith("/locations/"):
            return {"results": [{"name": "Test Junction", "coordinates": {"latitude": 5.6, "longitude": -0.2},
                                 "sensors": [{"id": 7, "parameter": {"name": "pm25"}}]}]}
        results = []
        for day, hours in hours_by_day.items():
            for h in hours:
                t = pd.Timestamp(day) + pd.Timedelta(hours=h)
                results.append({"value": value(t), "period": {"datetimeFrom": {"utc": t.strftime("%Y-%m-%dT%H:%M:%SZ")}}})
        return {"results": results}
    return get


def full_days(n, last="2026-12-09", upto=24):
    days = pd.date_range(end=last, periods=n, freq="D")
    return {d.strftime("%Y-%m-%d"): list(range(24 if d < pd.Timestamp(last) else upto)) for d in days}


def test_latest_evening_waits_for_the_decision_hour():
    assert latest_evening(datetime(2026, 12, 9, 17, 59, tzinfo=timezone.utc)) == pd.Timestamp("2026-12-08")
    assert latest_evening(datetime(2026, 12, 9, 18, 0, tzinfo=timezone.utc)) == pd.Timestamp("2026-12-09")


def test_forecast_for_tonight_when_coverage_is_good(model):
    raw, places = fetch(fake_get(full_days(12, upto=21)), [1], NOW)
    out = build(raw, places, model, NOW)
    site = out["sites"][0]
    assert site["name"] == "Test Junction" and site["now"] == vary(pd.Timestamp("2026-12-09 20:00"))
    f = site["forecast"]
    assert f["d"] == "2026-12-09" and f["for"] == "2026-12-10"
    assert 0 <= f["p"] <= 1 and f["warn"] == (f["p"] >= model.threshold)
    assert len(f["c"]) == len(model.features)


def test_thin_evening_falls_back_to_the_last_good_one(model):
    days = full_days(12)
    days["2026-12-09"] = [6, 7, 13, 14, 19]  # 4 hours before 18:00: below the 6-hour rule
    raw, places = fetch(fake_get(days), [1], NOW)
    f = build(raw, places, model, NOW)["sites"][0]["forecast"]
    assert f["d"] == "2026-12-08"


def test_readings_after_the_cutoff_do_not_change_the_forecast(model):
    days = full_days(12, upto=24)
    calm = fetch(fake_get(days), [1], NOW)
    spiky = fetch(fake_get(days, value=lambda t: 400.0 if (t.date() == pd.Timestamp("2026-12-09").date() and t.hour >= 18) else vary(t)), [1], NOW)
    a = build(*calm, model, NOW)["sites"][0]["forecast"]
    b = build(*spiky, model, NOW)["sites"][0]["forecast"]
    assert a["d"] == b["d"] == "2026-12-09" and a["p"] == b["p"]


def test_no_readings_means_no_forecast(model):
    raw, places = fetch(fake_get({}), [1], NOW)
    site = build(raw, places, model, NOW)["sites"][0]
    assert site["now"] is None and site["forecast"] is None
