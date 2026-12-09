"""Build the website's data file: every evening's warning and what happened next.

The website (``site/``) is static: it cannot run Python. So this module runs the
saved final model over the archive once and writes ``site/data/forecasts.json``.
The page only reads that file.

Only evenings from ``config.TEST_START`` on are exported. The model never saw
them while it was trained or tuned, so the track record the site shows is the
honest test-season one, not a replay of days it learnt from.

Each evening uses exactly what ``src.predict.predict_next_day`` would use that
evening: features come from ``make_features``, which reads nothing dated after
the evening. ``tests/test_site.py`` checks the two agree.

Run: ``python -m src.site_data``
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from src import config
from src.explain import contributions
from src.labels import make_next_day_label
from src.predict import TODAY_COLUMN, TrainedModel, load_model

SITE_FILE = config.ROOT / "site" / "data" / "forecasts.json"
NAMES = {"5.651_-0.186": "North sensor", "5.568_-0.206": "South sensor"}
"""Plain names for the two places we model. We do not know the exact street or
school, so the site gives the coordinates instead of guessing a neighbourhood."""


def _outcome(today, warn: bool, label) -> str:
    if pd.isna(today):  # no reading before the cut-off, so no forecast was made
        return "bad_no_forecast" if not pd.isna(label) and label == 1 else "no_prediction"
    if pd.isna(label):
        return "unknown"  # no full-day reading for tomorrow, so nothing to check against
    if warn:
        return "caught" if label == 1 else "false_alarm"
    return "missed" if label == 1 else "correct_safe"


def _num(x, digits: int):
    return None if pd.isna(x) else round(float(x), digits)


def _why(row: pd.Series, features: list, prob) -> dict:
    """The inputs (``x``) and their pushes on the log-odds (``c``), for evenings with a forecast."""
    if pd.isna(prob) or f"c_{features[0]}" not in row:
        return {}
    return {"x": [_num(row[f"x_{f}"], 2) for f in features],
            "c": [_num(row[f"c_{f}"], 3) for f in features]}


def evenings(daily: pd.DataFrame, model: TrainedModel) -> pd.DataFrame:
    """One row per site and evening from the test season on, with the model's answer."""
    labelled = make_next_day_label(daily)
    feats = model.make_features(daily)
    feats["prob"] = model.pipeline.predict_proba(feats[model.features])[:, 1]
    split = contributions(model.pipeline, feats[model.features])
    extra = []
    if split is not None:  # one column per input: its push on the log-odds
        terms, _ = split
        for f in model.features:
            feats[f"c_{f}"] = terms[f]
        extra = [f"c_{f}" for f in model.features]
    feats = feats.rename(columns={f: f"x_{f}" for f in model.features})
    xs = [f"x_{f}" for f in model.features]
    rows = labelled.merge(feats[["site", "date", "prob", *xs, *extra]], on=["site", "date"], how="left")
    rows = rows.loc[rows["date"] >= pd.Timestamp(config.TEST_START)].copy()
    rows["today"] = rows[TODAY_COLUMN]
    rows.loc[rows["today"].isna(), "prob"] = float("nan")  # predict_next_day says "no_data"
    rows["warn"] = rows["prob"] >= model.threshold
    rows["naive_warn"] = rows["today"] > config.PM25_THRESHOLD
    rows["outcome"] = [_outcome(t, w, y) for t, w, y in zip(rows["today"], rows["warn"], rows["label"])]
    rows["naive_outcome"] = [
        _outcome(t, w, y) for t, w, y in zip(rows["today"], rows["naive_warn"], rows["label"])
    ]
    return rows.reset_index(drop=True)


def summary(rows: pd.DataFrame, column: str = "outcome") -> dict:
    """Counts of each outcome, plus recall and precision over the scored evenings."""
    counts = rows[column].value_counts()
    n = {k: int(counts.get(k, 0)) for k in
         ["caught", "missed", "bad_no_forecast", "false_alarm", "correct_safe", "no_prediction",
          "unknown"]}
    bad = n["caught"] + n["missed"]
    warned = n["caught"] + n["false_alarm"]
    n["scored"] = bad + n["false_alarm"] + n["correct_safe"]
    n["bad_days"] = bad  # bad days that had a forecast: recall's denominator
    n["all_bad"] = bad + n["bad_no_forecast"]  # every bad day in the archive
    n["recall"] = round(n["caught"] / bad, 4) if bad else None
    n["precision"] = round(n["caught"] / warned, 4) if warned else None
    return n


def _intercept(model: TrainedModel):
    last = model.pipeline[-1]
    return round(float(last.intercept_[0]), 4) if hasattr(last, "intercept_") else None


def build(daily: pd.DataFrame | None = None, model: TrainedModel | None = None) -> dict:
    """Everything the website shows, as plain JSON-ready data."""
    daily = pd.read_csv(config.DAILY_PM25_FILE) if daily is None else daily
    model = model or load_model()
    if model is None:
        raise SystemExit("No saved model in models/. Run scripts/train_final.py first.")
    meta_file = json.loads((config.MODELS / "final_model.json").read_text())
    sites = pd.read_csv(config.SITES_FILE).drop_duplicates("colocation_group")

    rows = evenings(daily, model)
    out_sites = []
    for site, g in rows.groupby("site", sort=False):
        if g["today"].notna().sum() == 0:
            continue  # sensor stopped before the test season (e.g. 5.551_-0.200)
        where = sites.loc[sites["colocation_group"] == site].iloc[0]
        out_sites.append({
            "id": site,
            "name": NAMES.get(site, site),
            "lat": float(where["lat"]),
            "lon": float(where["lon"]),
            "model": summary(g),
            "naive": summary(g, "naive_outcome"),
            "evenings": [
                {"d": d.strftime("%Y-%m-%d"), "mean": _num(m, 1), "today": _num(t, 1),
                 "p": _num(p, 4), "warn": bool(w), "next": _num(nx, 1), "outcome": o,
                 **_why(r, model.features, p)}
                for (_, r), d, m, t, p, w, nx, o in zip(
                    g.iterrows(), g["date"], g["pm25_mean"], g["today"], g["prob"],
                    g["warn"], g["pm25_target"], g["outcome"])
            ],
        })
    out_sites.sort(key=lambda s: -s["lat"])  # north first, as on a map
    kept = rows.loc[rows["site"].isin([s["id"] for s in out_sites])]
    with_data = kept.loc[kept["today"].notna(), "date"]
    return {
        "meta": {
            "model": model.name,
            "features": list(model.features),
            "intercept": _intercept(model),
            "threshold": model.threshold,
            "trained_on": meta_file.get("trained_on"),
            "recall_target": meta_file.get("recall_target"),
            "decision_hour": config.DECISION_HOUR,
            "pm25_threshold": config.PM25_THRESHOLD,
            "who_guideline": config.WHO_24H_GUIDELINE,
            "test_start": config.TEST_START,
            "first_evening": with_data.min().strftime("%Y-%m-%d"),
            "last_evening": with_data.max().strftime("%Y-%m-%d"),
            "model_all": summary(kept),
            "naive_all": summary(kept, "naive_outcome"),
        },
        "sites": out_sites,
    }


def write(path: Path = SITE_FILE) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(build(), separators=(",", ":")) + "\n")
    return path


if __name__ == "__main__":
    print(f"Wrote {write()}")
