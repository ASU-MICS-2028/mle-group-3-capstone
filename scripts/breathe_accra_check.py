"""Run the outside check at the 15 Breathe Accra sites, as fixed in docs/breathe_accra_check.md.

Step 1 (compare instruments) is written to file before Step 2 (score) runs.
Writes reports/breathe_accra/. Needs the files from scripts/download_breathe_accra.py.
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import joblib
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.evaluate import block_bootstrap_ci, threshold_for_recall, threshold_metrics
from src.outside_check import (
    compare_instruments, counts, daily_from_openaq, period, scored_rows, site_table,
)

PAIRS = [(3025593, "5.568_-0.206"), (3025587, "5.651_-0.186"), (3025594, "5.651_-0.186")]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", default=config.OPENAQ_RAW_DIR, type=Path)
    parser.add_argument("--out", default=config.ROOT / "reports" / "breathe_accra", type=Path)
    args = parser.parse_args()
    warnings.filterwarnings("ignore", category=UserWarning)
    config.set_seed()
    args.out.mkdir(parents=True, exist_ok=True)

    folders = sorted(p for p in args.raw.iterdir() if p.is_dir())
    names = {f"openaq-{p.name}": pd.read_csv(next(p.glob("*.csv.gz")), nrows=1)["location"].iloc[0]
             for p in folders}
    daily = daily_from_openaq(sorted(args.raw.rglob("*.csv.gz")))
    daily["date"] = pd.to_datetime(daily["date"])

    quality = daily.groupby("site").agg(
        days=("date", "size"), full_days=("pm25_mean", "count"),
        qc_blanked_days=("qc_flag", lambda s: int((s.fillna("") != "").sum())))
    quality.insert(0, "name", quality.index.map(names))
    quality.to_csv(args.out / "coverage_and_qc.csv")

    # Step 1: compare the instruments (changes nothing).
    ours = pd.read_csv(config.DAILY_PM25_FILE, parse_dates=["date"])
    ours = ours.loc[ours["date"] >= "2024-08-20"]
    step1 = []
    for location_id, our_site in PAIRS:
        site = f"openaq-{location_id}"
        theirs = daily.loc[daily["site"] == site, ["date", "pm25_mean"]]
        mine = ours.loc[ours["site"] == our_site, ["date", "pm25_mean"]]
        step1.append({"breathe_site": site, "name": names[site], "our_site": our_site,
                      **compare_instruments(mine, theirs)})
    step1 = pd.DataFrame(step1)
    step1.round(4).to_csv(args.out / "step1_instruments.csv", index=False)
    print("Step 1, instruments:\n", step1.round(3).to_string(index=False), "\n")

    # Step 2: score the saved model, unchanged, beside the simple rule.
    meta = json.loads((config.MODELS / "final_model.json").read_text())
    model = joblib.load(config.MODELS / "final_model.joblib")
    rows = scored_rows(daily, model, meta)
    rows.insert(1, "name", rows["site"].map(names))
    keep = ["site", "name", "date", "target_date", "label", "pm25_today",
            "model_prob", "model_warn", "naive_warn"]
    rows[keep].to_csv(args.out / "predictions.csv", index=False, date_format="%Y-%m-%d")

    for name in ("main", "context"):
        table = site_table(period(rows, name))
        table.insert(1, "name", table["site"].map(names).fillna(""))
        table.round(4).to_csv(args.out / f"step2_sites_{name}.csv", index=False)
    main_rows = period(rows, "main")
    print("Step 2, main period, pooled:")
    print(site_table(main_rows).query("site == 'pooled'").round(3).to_string(index=False))

    # Matched: the model's line moved so it catches as many bad days as the simple rule.
    y, prob = main_rows["label"].to_numpy(), main_rows["model_prob"].to_numpy()
    naive_recall = counts(y, main_rows["naive_warn"])["recall"]
    cut = threshold_for_recall(y, prob, naive_recall)
    matched = {"simple_rule_recall": naive_recall, "model_line": cut, **counts(y, prob >= cut)}
    pd.DataFrame([matched]).round(4).to_csv(args.out / "step2_matched.csv", index=False)
    print("\nMatched:", {k: round(v, 4) for k, v in matched.items()})

    def rec(col):
        return lambda s: threshold_metrics(s["label"], s[col])["recall"]

    def prec(col):
        return lambda s: threshold_metrics(s["label"], s[col])["precision"]

    specs = {
        ("model", "recall"): rec("model_warn"), ("model", "precision"): prec("model_warn"),
        ("simple rule", "recall"): rec("naive_warn"), ("simple rule", "precision"): prec("naive_warn"),
        ("model - simple rule", "recall"): lambda s: rec("model_warn")(s) - rec("naive_warn")(s),
        ("model - simple rule", "precision"): lambda s: prec("model_warn")(s) - prec("naive_warn")(s),
    }
    ci = []
    for (method, metric), fn in specs.items():
        est, low, high = block_bootstrap_ci(main_rows, fn, n_boot=2000, seed=config.SEED)
        ci.append({"method": method, "metric": metric, "estimate": est, "ci_low": low, "ci_high": high})
    ci = pd.DataFrame(ci)
    ci.round(4).to_csv(args.out / "step2_ci.csv", index=False)
    print("\n95% intervals (week blocks, 2000 resamples):\n", ci.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
