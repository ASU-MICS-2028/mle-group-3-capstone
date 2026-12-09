"""Run the pre-registered experiments (docs/experiment_protocol.md).

Tuning period only: the test season is dropped before any experiment sees it.
Writes reports/experiments/*.csv and reports/figures/experiments_paired.png.

    python scripts/run_experiments.py                       # D1-D3, F1-M5, L1-L3
    python scripts/run_experiments.py --old-daily PATH      # also T1 (2019-2021 data)
"""

from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src import config  # noqa: E402
from src.data import CUTOFF_COLUMNS  # noqa: E402
from src.experiment import load_modelling_table  # noqa: E402
from src.experiments import (  # noqa: E402
    CROSS_SITE_FEATURES, MEMORY_FEATURES, adopted, boosting, current_model, ensemble,
    headline, lognormal, onset_separation, onset_weight, out_of_fold, paired_vs_current,
    random_split_predictions, recall_targets, recency_weight, threshold_by_month, tuning_table,
)
from src.features import CALENDAR_FEATURES, EXOGENOUS_FEATURES, PM_FEATURES, make_features  # noqa: E402
from src.models import random_forest  # noqa: E402
from src.tuning import monthly_folds, reference_predictions, summarise  # noqa: E402

OUT = config.ROOT / "reports" / "experiments"
CURRENT = "Current final model"


def fit_predict(build, features):
    def run(train, test):
        model = build().fit(train[features], train["label"].astype(int))
        return model.predict_proba(test[features])[:, 1]
    return run


def old_training_rows(path: Path) -> pd.DataFrame:
    """T1: labelled 2019-2021 rows with the same PM2.5 features (no drivers exist then)."""
    rows = load_modelling_table(daily_path=path, exogenous_path=Path("/nonexistent"))
    rows["date"] = pd.to_datetime(rows["date"])
    return rows.loc[pd.to_datetime(rows["target_date"]) < pd.Timestamp("2023-01-01")]


def on_rows(preds: pd.DataFrame, honest: pd.DataFrame) -> pd.DataFrame:
    """Restrict a leakage demo to the honest scored rows, with their fold and climatology."""
    keep = honest[["site", "date", "climatology", "fold"]]
    return keep.merge(preds.drop(columns=["climatology", "fold"], errors="ignore"),
                      on=["site", "date"])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--old-daily", type=Path, help="daily file for Nov 2019 - Mar 2021 (T1)")
    parser.add_argument("--n-boot", type=int, default=4000)
    args = parser.parse_args()
    warnings.filterwarnings("ignore")
    config.set_seed()
    OUT.mkdir(parents=True, exist_ok=True)

    daily = pd.read_csv(config.DAILY_PM25_FILE)
    tuning = tuning_table(load_modelling_table(), daily)
    assert tuning["date"].max() < pd.Timestamp(config.TEST_START)
    folds = monthly_folds(tuning)
    current = current_model()
    preds = {"Naive rule (tomorrow = today)": reference_predictions(tuning, folds),
             CURRENT: out_of_fold(current, tuning, folds)}
    honest = preds[CURRENT]

    # --- Challengers (one change each) ---
    challengers = {
        "F1 cross-site signal": (current_model(PM_FEATURES + CROSS_SITE_FEATURES), None),
        "F2 longer memory": (current_model(PM_FEATURES + MEMORY_FEATURES), None),
        "M1 log-normal regression": (lognormal(), None),
        "M2 onset weighting": (current_model(weight=onset_weight), None),
        "M3 recency weighting": (current_model(weight=recency_weight), None),
        "M4 ensemble LR + boosting": (ensemble(current, boosting()), None),
        "M5 monotonic boosting": (boosting(monotonic=True), None),
    }
    if args.old_daily:
        old = old_training_rows(args.old_daily)
        print(f"T1: {len(old)} labelled rows, {int(old['label'].sum())} bad days, "
              f"{old['date'].min():%Y-%m-%d} to {old['date'].max():%Y-%m-%d}")
        challengers["T1 more data (2019-2021)"] = (current, old)
    for name, (run, extra) in challengers.items():
        preds[name] = out_of_fold(run, tuning, folds, extra_train=extra)

    # Bonferroni over challengers (+1 for the allowed combined one) and 3 metrics.
    k = len(challengers) + 1
    level = 1 - 0.05 / (3 * k)
    paired, verdicts = [], {}
    for name in challengers:
        p = paired_vs_current(honest, preds[name], level=level, n_boot=args.n_boot)
        verdicts[name] = adopted(p)
        # Same draws (same seed), uncorrected 95% quantiles: reported, never used to adopt.
        p95 = paired_vs_current(honest, preds[name], level=0.95, n_boot=args.n_boot)
        p["ci95_low"], p["ci95_high"] = p95["ci_low"].to_numpy(), p95["ci_high"].to_numpy()
        paired.append(p.assign(challenger=name, level=level, adopted=verdicts[name]))
    paired = pd.concat(paired, ignore_index=True)

    # --- What leakage would have done (never eligible) ---
    rf = fit_predict(lambda: random_forest(min_samples_leaf=5, max_features="sqrt",
                                           class_weight=None, n_estimators=300), PM_FEATURES)
    leaked_today = make_features(daily.drop(columns=CUTOFF_COLUMNS))[["site", "date", *PM_FEATURES]]
    leaked_today.columns = ["site", "date", *[f"leak_{c}" for c in PM_FEATURES]]
    exo = pd.read_csv(config.EXOGENOUS_FILE, usecols=["site", "date", "cams_pm25", "cams_dust"])
    exo = exo.assign(site=exo["site"].astype(str),
                     date=pd.to_datetime(exo["date"]) - pd.Timedelta(days=1))
    exo.columns = ["site", "date", "cams_pm25_tomorrow", "cams_dust_tomorrow"]
    leaky = tuning.merge(leaked_today, on=["site", "date"], how="left").merge(
        exo, on=["site", "date"], how="left")
    assert len(leaky) == len(tuning) and (leaky["date"].values == tuning["date"].values).all()
    demos = {
        "R1 logistic on today only (honest)": out_of_fold(current_model(["pm25_today"]), tuning, folds),
        "Random forest, time folds (honest)": out_of_fold(rf, tuning, folds),
        "L1 current model, random split": on_rows(random_split_predictions(current, tuning), honest),
        "L1 random forest, random split": on_rows(random_split_predictions(rf, tuning), honest),
        "L2 today = full-day mean": out_of_fold(
            current_model([f"leak_{c}" for c in PM_FEATURES]), leaky, folds),
        "L3 + tomorrow's archived CAMS": out_of_fold(
            current_model(PM_FEATURES + ["cams_pm25_tomorrow", "cams_dust_tomorrow"]), leaky, folds),
    }

    # --- Tables ---
    def row(name, p, kind):
        return {"experiment": name, "kind": kind, **summarise(p), **headline(p)}

    table = pd.DataFrame(
        [row(n, p, "reference" if n.startswith("Naive") else "current" if n == CURRENT else "challenger")
         for n, p in preds.items()]
        + [row(n, p, "leakage demo" if n[0] == "L" else "honest reference") for n, p in demos.items()])
    table["adopted"] = table["experiment"].map(verdicts)
    table.round(4).to_csv(OUT / "experiments.csv", index=False)
    paired.round(4).to_csv(OUT / "paired_vs_current.csv", index=False)

    threshold = json.loads((config.ROOT / "reports" / "final_threshold.json").read_text())["threshold"]
    onset_separation(tuning, PM_FEATURES + CROSS_SITE_FEATURES + MEMORY_FEATURES
                     + EXOGENOUS_FEATURES + CALENDAR_FEATURES).round(4).to_csv(
        OUT / "d1_onset_separation.csv", index=False)
    threshold_by_month(honest, threshold).round(4).to_csv(OUT / "d2_threshold_by_month.csv", index=False)
    recall_targets(honest).round(4).to_csv(OUT / "d3_recall_targets.csv", index=False)
    season = np.where(honest["date"].dt.month.isin(config.HARMATTAN_MONTHS), "Harmattan", "other months")
    pd.concat([recall_targets(g).assign(season=s) for s, g in honest.groupby(season)]).round(4).to_csv(
        OUT / "d4_recall_targets_by_season.csv", index=False)

    # --- Figure: paired differences with their widened intervals ---
    fig, axes = plt.subplots(1, 3, figsize=(13, 0.45 * len(challengers) + 1.6), sharey=True)
    names = list(challengers)
    titles = {"A_pr_auc": "A. PR-AUC, all days", "B_bss_vs_persistence": "B. Brier skill",
              "C_pr_auc_clean_today": "C. PR-AUC, clean-today days"}
    for ax, (metric, title) in zip(axes, titles.items()):
        sub = paired.loc[paired["metric"] == metric].set_index("challenger").loc[names]
        ypos = np.arange(len(names))[::-1]
        colours = ["#15803d" if lo > 0 else "#b91c1c" if hi < 0 else "#64748b"
                   for lo, hi in zip(sub["ci_low"], sub["ci_high"])]
        ax.hlines(ypos, sub["ci_low"], sub["ci_high"], colors=colours, lw=2)
        ax.scatter(sub["difference"], ypos, c=colours, zorder=3)
        ax.axvline(0, color="#0f172a", lw=0.8)
        ax.set_title(title, fontsize=10)
        ax.set_yticks(ypos, names)
    fig.suptitle(f"Challenger minus current model, validation folds ({level:.1%} intervals)",
                 fontsize=11)
    fig.tight_layout()
    fig.savefig(config.FIGURES / "experiments_paired.png", dpi=150)

    show = ["experiment", "kind", "A_pr_auc", "B_bss_vs_persistence", "C_pr_auc_clean_today",
            "matched_precision", "onset_recall_at_matched", "adopted"]
    print(table[show].round(3).to_string(index=False))
    print(f"\nIntervals at {level:.2%} (K = {k}, 3 metrics, {args.n_boot} draws)")
    print(paired[["challenger", "metric", "difference", "ci_low", "ci_high", "ci95_low", "ci95_high"]].round(3).to_string(index=False))
    print("\nAdopted:", [n for n, ok in verdicts.items() if ok] or "none")


if __name__ == "__main__":
    main()
