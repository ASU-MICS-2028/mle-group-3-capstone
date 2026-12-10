"""The website's data file tells the same story as the model and the test results."""
import json
import math
import re
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from src import config
from src.predict import load_model, predict_next_day
from src.site_data import SITE_FILE, build, evenings

SITE = config.ROOT / "site"
SCORED = {"caught", "missed", "false_alarm", "correct_safe"}


@pytest.fixture(scope="module")
def model():
    return load_model()


@pytest.fixture(scope="module")
def daily():
    return pd.read_csv(config.DAILY_PM25_FILE)


@pytest.fixture(scope="module")
def built(daily, model):
    return json.loads(json.dumps(build(daily, model)))  # same types as the committed file


def test_committed_file_is_up_to_date(built):
    """If this fails, run: python -m src.site_data"""
    saved = json.loads(SITE_FILE.read_text())
    assert saved["meta"] == built["meta"]
    assert [s["id"] for s in saved["sites"]] == [s["id"] for s in built["sites"]]
    for old, new in zip(saved["sites"], built["sites"]):
        assert len(old["evenings"]) == len(new["evenings"])
        for a, b in zip(old["evenings"], new["evenings"]):
            assert {k: v for k, v in a.items() if k != "p"} == {k: v for k, v in b.items() if k != "p"}
            assert (a["p"] is None) == (b["p"] is None)
            if a["p"] is not None:
                assert a["p"] == pytest.approx(b["p"], abs=2e-4)


def test_scored_evenings_match_the_test_predictions(built):
    rows = pd.DataFrame([{"site": s["id"], **e} for s in built["sites"] for e in s["evenings"]])
    scored = rows.loc[rows["outcome"].isin(SCORED)]
    preds = pd.read_csv(config.ROOT / "reports" / "test_predictions.csv")
    merged = preds.merge(scored, left_on=["site", "date"], right_on=["site", "d"], how="outer",
                         indicator=True)
    assert (merged["_merge"] == "both").all(), "site and test set score different evenings"
    assert len(merged) == len(preds)
    assert merged["p"].to_numpy() == pytest.approx(merged["model_prob"].to_numpy(), abs=1e-4)
    assert (merged["warn"] == merged["model_warn"].astype(bool)).all()
    bad = merged["outcome"].isin(["caught", "missed"])
    assert (bad == (merged["label"] == 1)).all()


def test_summary_matches_results_final(built):
    results = pd.read_csv(config.ROOT / "reports" / "results_final.csv")
    def row(subset, method):
        return results.loc[(results["subset"] == subset) & (results["method"] == method)].iloc[0]
    checks = [("all", built["meta"]["model_all"], built["meta"]["naive_all"])]
    checks += [(f"site {s['id']}", s["model"], s["naive"]) for s in built["sites"]]
    for subset, ours, naive in checks:
        for method, mine in [("final model", ours), ("naive rule", naive)]:
            r = row(subset, method)
            assert mine["scored"] == r["rows"] and mine["bad_days"] == r["positives"]
            assert mine["recall"] == pytest.approx(r["recall"], abs=1e-4)
            assert mine["precision"] == pytest.approx(r["precision"], abs=1e-4)
    # Bad days with no reading before 18:00 are shown too, not hidden as "no prediction".
    split = pd.read_csv(config.ROOT / "reports" / "split_summary.csv").query("split == 'test'")
    totals = dict(zip(split["site"], split["positives"]))
    assert built["meta"]["model_all"]["all_bad"] == totals["all"]
    for s in built["sites"]:
        assert s["model"]["all_bad"] == totals[s["id"]]


def test_each_evening_matches_predict_next_day(built, daily, model):
    """The site computes features once for all days; the app predicts one evening at a time."""
    for s in built["sites"]:
        ev = s["evenings"]
        sample = {"2025-10-01", built["meta"]["last_evening"],
                  next(e["d"] for e in ev if e["outcome"] == "no_prediction" and e["d"] > "2025-10-01"),
                  next(e["d"] for e in ev if e["warn"]),
                  next(e["d"] for e in ev if e["outcome"] == "missed")}
        rows = daily.loc[daily["site"] == s["id"]]
        by_date = {e["d"]: e for e in ev}
        for d in sorted(sample):
            f = predict_next_day(rows, date.fromisoformat(d), s["id"], model)
            e = by_date[d]
            assert f.status == ("no_data" if e["today"] is None else "warning" if e["warn"] else "safe")
            if e["p"] is not None:
                assert f.probability == pytest.approx(e["p"], abs=1e-4)


def test_later_days_cannot_change_an_evening(daily, model):
    """No leakage: scrambling everything after evening D leaves D's chance unchanged."""
    d = pd.Timestamp("2026-01-09")
    before = evenings(daily, model)
    changed = daily.copy()
    later = pd.to_datetime(changed["date"]) > d
    for col in ["pm25_mean", "pm25_to_cutoff", "pm25_last6h", "pm25_peak_hour"]:
        changed.loc[later, col] = changed.loc[later, col] * 3 + 50
    after = evenings(changed, model)
    pick = lambda t: t.loc[t["date"] <= d].set_index(["site", "date"])["prob"]
    pd.testing.assert_series_equal(pick(before), pick(after))


@pytest.mark.parametrize("page", ["index.html", "record.html", "about.html"])
def test_page_has_title_icons_description_and_working_links(page):
    html = (SITE / page).read_text()
    title = re.search(r"<title>(.+?)</title>", html).group(1)
    assert title == "AirWatch Accra" if page == "index.html" else title.endswith(" · AirWatch Accra")
    assert re.search(r'<meta name="description" content="[^"]{40,}"', html)
    assert re.search(r'<link rel="icon" href="assets/icon.svg" type="image/svg\+xml">', html)
    assert 'rel="apple-touch-icon" href="assets/apple-touch-icon.png"' in html
    for ref in re.findall(r'(?:href|src)="([^"#]+)', html):
        if ref.startswith("https://"):
            continue
        assert not ref.startswith("/"), f"{ref} breaks under the /mle-group-3-capstone/ Pages path"
        target = SITE / ref.split("?")[0]
        assert (target / "index.html" if target.is_dir() else target).exists(), ref


def test_why_adds_up_to_the_chance(built):
    """Each evening's input pushes plus the intercept give back the model's chance."""
    meta = built["meta"]
    assert meta["intercept"] is not None and len(meta["features"]) == 8
    checked = 0
    for s in built["sites"]:
        for e in s["evenings"]:
            if e["p"] is None:
                assert "c" not in e
                continue
            logit = meta["intercept"] + sum(e["c"])
            assert abs(1 / (1 + math.exp(-logit)) - e["p"]) < 0.005, e["d"]
            checked += 1
    assert checked > 400


def test_place_search_stays_in_greater_accra_and_never_autocompletes():
    """Nominatim's usage policy forbids search-as-you-type; the Live page searches only on submit."""
    js = (SITE / "assets" / "app.js").read_text()
    assert "https://nominatim.openstreetmap.org/search?" in js
    for part in ("countrycodes=gh", "bounded=1", "viewbox=", "/Greater Accra/"):
        assert part in js, part
    near = js[js.index("function nearYou("):]
    near = near[: near.index("\n}\n")]
    assert '$("#find").addEventListener("submit"' in near
    assert not re.search(r'addEventListener\("(input|keyup|keydown|keypress)"', near)
