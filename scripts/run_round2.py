"""Round 2, experiment C1: forecast on evenings with 6+ hours of readings before 18:00.

Rules: docs/experiment_protocol.md, "Round 2" (frozen before this ran). Tuning period
only; the test season is dropped before anything is scored. The model is fitted on
exactly the current model's rows in every fold; C1 only adds forecasts on evenings
where the current rule gives none.

    python scripts/build_data.py --min-cut-hours 6 --out data/interim/cut6/daily_pm25.csv
    python scripts/run_round2.py --relaxed data/interim/cut6/daily_pm25.csv
    python scripts/run_round2.py --relaxed data/interim/cut6/daily_pm25.csv --test-look

``--test-look`` is the one further look at the test season that the protocol allows
once C1 is adopted on validation: the saved final model, unchanged, scored with and
without the added evenings. It writes separate files labelled as another look.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src import config  # noqa: E402
from src.experiment import load_modelling_table  # noqa: E402
from src.experiments import current_model, out_of_fold, tuning_table  # noqa: E402
from src.features import PM_FEATURES  # noqa: E402
from src.models import logistic_regression  # noqa: E402
from src.tuning import monthly_folds  # noqa: E402
from src.validation import season_split  # noqa: E402

OUT = config.ROOT / "reports" / "experiments"


def counts(y: np.ndarray, prob: np.ndarray, t: float) -> dict:
    warn = np.nan_to_num(prob, nan=-1.0) >= t  # no forecast = no warning
    caught = int((warn & (y == 1)).sum())
    return {"threshold": round(float(t), 4), "caught": caught, "missed": int(((~warn) & (y == 1)).sum()),
            "false_alarms": int((warn & (y == 0)).sum()), "bad_days": int((y == 1).sum()),
            "recall_all_bad_days": round(caught / max(int((y == 1).sum()), 1), 4)}


def at_equal_false_alarms(y: np.ndarray, prob: np.ndarray, max_fa: int) -> dict:
    """Lowest threshold whose false alarms are at or below ``max_fa``."""
    for t in np.unique(prob[~np.isnan(prob)]):  # ascending: first fit is the lowest
        c = counts(y, prob, t)
        if c["false_alarms"] <= max_fa:
            return c
    return counts(y, prob, np.inf)


def test_look(relaxed_path: Path, threshold: float) -> None:
    """Another look at the test season, allowed only because C1 was adopted on validation."""
    import joblib
    verdict = json.loads((OUT / "round2_c1_verdict.json").read_text())
    assert verdict["adopted"], "the protocol allows this look only after adoption"
    model = joblib.load(config.MODELS / "final_model.joblib")
    features = json.loads((config.MODELS / "final_model.json").read_text())["features"]
    key = ["site", "date"]
    test = season_split(load_modelling_table())["test"].reset_index(drop=True)
    relaxed = load_modelling_table(daily_path=relaxed_path)
    relaxed["date"] = pd.to_datetime(relaxed["date"])
    test["date"] = pd.to_datetime(test["date"])
    r = test[key].merge(relaxed[key + features], on=key, how="left", validate="1:1")
    y = test["label"].astype(int).to_numpy()
    cur = np.where(test["pm25_today"].notna(), model.predict_proba(test[features])[:, 1], np.nan)
    add = test["pm25_today"].isna().to_numpy() & r["pm25_today"].notna().to_numpy()
    c1 = cur.copy()
    if add.any():
        c1[add] = model.predict_proba(r.loc[add, features])[:, 1]
    saved = pd.read_csv(config.ROOT / "reports" / "test_predictions.csv", parse_dates=["date"])
    check = test.assign(prob=cur).dropna(subset=["prob"]).merge(saved, on=key, validate="1:1")
    assert len(check) == len(saved) and np.allclose(check["prob"], check["model_prob"], atol=1e-9)
    rows = [{"arm": "Current (14 hours before 18:00)", **counts(y, cur, threshold)},
            {"arm": "C1 (6 hours before 18:00)", **counts(y, c1, threshold)},
            {"arm": "C1, added evenings only", **counts(y[add], c1[add], threshold)}]
    table = pd.DataFrame(rows)
    table.insert(1, "evenings", [len(y), len(y), int(add.sum())])
    table.insert(2, "with_forecast", [int(np.isfinite(cur).sum()), int(np.isfinite(c1).sum()), int(add.sum())])
    table.to_csv(OUT / "round2_c1_test_another_look.csv", index=False)
    test.assign(prob_current=cur, prob_c1=c1, added=add)[key + ["label", "prob_current", "prob_c1", "added"]] \
        .to_csv(OUT / "round2_c1_test_another_look_predictions.csv", index=False, date_format="%Y-%m-%d")
    print(table.to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--relaxed", type=Path, required=True, help="daily file built with --min-cut-hours 6")
    parser.add_argument("--test-look", action="store_true", help="the one further test-season look (after adoption)")
    args = parser.parse_args()
    if args.test_look:
        test_look(args.relaxed, json.loads((config.MODELS / "final_model.json").read_text())["threshold"])
        return
    config.set_seed()
    threshold = json.loads((config.MODELS / "final_model.json").read_text())["threshold"]

    strict_daily = pd.read_csv(config.DAILY_PM25_FILE)
    relaxed_daily = pd.read_csv(args.relaxed)
    key = ["site", "date"]
    both = strict_daily.merge(relaxed_daily, on=key, suffixes=("", "_r"), validate="1:1")
    assert len(both) == len(strict_daily) == len(relaxed_daily)
    assert both["pm25_mean"].equals(both["pm25_mean_r"]), "C1 must not change any full-day mean (labels)"

    tuning = tuning_table(load_modelling_table(), strict_daily)
    assert tuning["date"].max() < pd.Timestamp(config.TEST_START)
    relaxed = load_modelling_table(daily_path=args.relaxed)
    relaxed["date"] = pd.to_datetime(relaxed["date"])
    relaxed = tuning[key + ["label"]].merge(relaxed[key + ["label"] + PM_FEATURES], on=key,
                                            suffixes=("", "_r"), how="left", validate="1:1")
    assert (relaxed["label"] == relaxed["label_r"]).all(), "labels differ between the two files"

    folds = monthly_folds(tuning)
    parts = []
    for fold in folds:
        train, test = tuning.loc[fold.train_index], tuning.loc[fold.test_index]
        if test.empty:
            continue
        model = logistic_regression(C=0.1, class_weight=None)  # = current_model(), fitted once
        model.fit(train[PM_FEATURES], train["label"].astype(int))
        part = test[key + ["label"]].copy()
        part["fold"] = fold.test_start.strftime("%Y-%m")
        part["prob_current"] = np.where(test["pm25_today"].notna(),
                                        model.predict_proba(test[PM_FEATURES])[:, 1], np.nan)
        r = relaxed.loc[fold.test_index]
        added = test["pm25_today"].isna().to_numpy() & r["pm25_today"].notna().to_numpy()
        part["added"] = added
        part["prob_c1"] = part["prob_current"]
        if added.any():
            part.loc[added, "prob_c1"] = model.predict_proba(r.loc[added, PM_FEATURES])[:, 1]
        parts.append(part)
    preds = pd.concat(parts, ignore_index=True)

    # The current arm must reproduce round 1's out-of-fold predictions exactly.
    r1 = out_of_fold(current_model(), tuning, folds).set_index(key)["prob"]
    mine = preds.dropna(subset=["prob_current"]).set_index(key)["prob_current"]
    assert np.allclose(mine.loc[r1.index], r1, atol=1e-12) and len(mine) == len(r1)

    y = preds["label"].astype(int).to_numpy()
    cur, c1 = preds["prob_current"].to_numpy(), preds["prob_c1"].to_numpy()
    base = counts(y, cur, threshold)
    rows = [
        {"arm": "Current (14 hours before 18:00)", "rule": "deployed threshold", **base},
        {"arm": "C1 (6 hours before 18:00)", "rule": "deployed threshold", **counts(y, c1, threshold)},
        {"arm": "C1 (6 hours before 18:00)", "rule": "equal false alarms",
         **at_equal_false_alarms(y, c1, base["false_alarms"])},
    ]
    add = preds["added"].to_numpy()
    rows.append({"arm": "C1, added evenings only", "rule": "deployed threshold",
                 **counts(y[add], c1[add], threshold)})
    table = pd.DataFrame(rows)
    table.insert(2, "evenings", [len(y), len(y), len(y), int(add.sum())])
    table.insert(3, "with_forecast", [int(np.isfinite(cur).sum()), int(np.isfinite(c1).sum()),
                                      int(np.isfinite(c1).sum()), int(add.sum())])

    rule1 = table.loc[2, "caught"] >= base["caught"] + 1
    rule2 = table.loc[3, "caught"] >= table.loc[3, "false_alarms"]
    verdict = {"rule1_more_catches_at_equal_false_alarms": bool(rule1),
               "rule2_added_warnings_right_at_least_as_often_as_wrong": bool(rule2),
               "adopted": bool(rule1 and rule2), "threshold": threshold,
               "no_forecast_current": int(np.isnan(cur).sum()), "no_forecast_c1": int(np.isnan(c1).sum()),
               "bad_days_without_forecast_current": int((np.isnan(cur) & (y == 1)).sum()),
               "bad_days_without_forecast_c1": int((np.isnan(c1) & (y == 1)).sum())}
    OUT.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT / "round2_c1_coverage.csv", index=False)
    preds.to_csv(OUT / "round2_c1_predictions.csv", index=False, date_format="%Y-%m-%d")
    (OUT / "round2_c1_verdict.json").write_text(json.dumps(verdict, indent=2) + "\n")
    print(table.to_string(index=False))
    print(json.dumps(verdict, indent=2))


if __name__ == "__main__":
    main()
