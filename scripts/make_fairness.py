"""Fairness review outputs (E2, E3; issues #17, #18).

Always (from files already in reports/, no data download needed):
  reports/fairness_by_site.csv        recall/precision by site, season period and both,
                                      for the final model and the naive rule (test season)
  reports/sensor_coverage.csv         every sensor id with PM2.5 data, months, position
  reports/figures/fairness_sensor_coverage.png   sensor x month data coverage
  reports/figures/fairness_sensor_positions.png  where the sensors are, with a "nearby" ring

With --mitigation (needs data/processed/ built by the data scripts):
  The per-site threshold mitigation. Its rule is fixed BEFORE it touches the test season:
  1. pooled validation-fold predictions for the selected model (same folds as M6);
  2. one threshold per site reaching config.RECALL_TARGET on that site's folds;
  3. applied once to reports/test_predictions.csv.
  Writes reports/fairness_site_thresholds.csv and adds "validation folds" rows and
  "final model + site thresholds" rows to reports/fairness_by_site.csv.

Usage:  python scripts/make_fairness.py [--mitigation]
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
from src.fairness import (  # noqa: E402
    add_unscored_bad_days,
    apply_site_thresholds,
    disaggregate,
    haversine_km,
    parse_position,
    sensor_summary,
    site_thresholds,
)

REPORTS = config.ROOT / "reports"
PREDICTIONS = REPORTS / "test_predictions.csv"
COMPLETENESS = REPORTS / "data_completeness.csv"
THRESHOLD = REPORTS / "final_threshold.json"
SPLIT_SUMMARY = REPORTS / "split_summary.csv"


def coverage_figure(completeness: pd.DataFrame, path: Path) -> None:
    pm = completeness.loc[completeness["p2_rows"] > 0]
    grid = pm.pivot_table(index="sensor_id", columns="month", values="p2_day_coverage")
    months = pd.period_range(completeness["month"].min(), completeness["month"].max(), freq="M")
    grid = grid.reindex(columns=months.astype(str))
    fig, ax = plt.subplots(figsize=(11, 0.32 * len(grid) + 1.6))
    image = ax.imshow(grid.to_numpy(), aspect="auto", cmap="Blues", vmin=0, vmax=1,
                      interpolation="nearest")
    ax.set_yticks(range(len(grid)), [str(s) for s in grid.index], fontsize=8)
    ax.set_xticks(range(0, len(months), 3), [str(m) for m in months[::3]], rotation=45,
                  ha="right", fontsize=8)
    ax.set_ylabel("Sensor id (PM2.5)")
    ax.set_title("Share of days with any PM2.5 reading, by sensor and month (white = no file "
                 "or no reading)", fontsize=10)
    fig.colorbar(image, ax=ax, fraction=0.025, label="share of days")
    fig.text(0.01, 0.01, "Source: reports/data_completeness.csv (scripts/assess_data.py); "
             "figure: scripts/make_fairness.py", fontsize=7)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def positions_figure(modelled_sites: list[str], sensors: pd.DataFrame, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(6.5, 6))
    radius = config.COVERAGE_RADIUS_KM
    centre_lat = config.ACCRA_LATITUDE
    km_per_deg_lon = haversine_km(centre_lat, 0, centre_lat, 1)
    km_per_deg_lat = haversine_km(0, 0, 1, 0)

    other = sensors.dropna(subset=["lat", "lon"])
    if not other.empty:
        ax.scatter(other["lon"], other["lat"], s=18, c="grey", marker="x",
                   label="other sensor ids (not modelled)")
    for site in modelled_sites:
        lat, lon = parse_position(site)
        ring = plt.matplotlib.patches.Ellipse(
            (lon, lat), 2 * radius / km_per_deg_lon, 2 * radius / km_per_deg_lat,
            fill=True, alpha=0.15, color="tab:blue")
        ax.add_patch(ring)
        ax.scatter([lon], [lat], s=60, c="tab:blue", zorder=3)
        ax.annotate(site, (lon, lat), textcoords="offset points", xytext=(6, 6), fontsize=9)
    ax.scatter([config.ACCRA_LONGITUDE], [config.ACCRA_LATITUDE], marker="*", s=120, c="black",
               label="config.ACCRA_LATITUDE/LONGITUDE (weather point)")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_aspect(km_per_deg_lat / km_per_deg_lon)
    pad = 0.08
    lats = [parse_position(s)[0] for s in modelled_sites] + [config.ACCRA_LATITUDE]
    lons = [parse_position(s)[1] for s in modelled_sites] + [config.ACCRA_LONGITUDE]
    ax.set_xlim(min(lons) - pad, max(lons) + pad)
    ax.set_ylim(min(lats) - pad, max(lats) + pad)
    ax.set_title(f"Modelled sensor sites with a {radius:g} km 'nearby' ring "
                 "(config.COVERAGE_RADIUS_KM)", fontsize=10)
    ax.legend(loc="lower left", fontsize=8)
    ax.grid(alpha=0.3)
    fig.text(0.01, 0.01, "Positions from site names (3 decimals). Figure: scripts/make_fairness.py",
             fontsize=7)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def mitigation(preds: pd.DataFrame, splits: dict[str, pd.DataFrame]
               ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per-site thresholds from validation folds, then one application to the test season."""
    from src.final import load_selected
    from src.tuning import monthly_folds, out_of_sample

    tuning = pd.concat([splits["train"], splits["validation"]], ignore_index=True)
    candidate = load_selected()
    cv = out_of_sample(candidate, tuning, monthly_folds(tuning))
    thresholds = site_thresholds(cv)
    shared = float(thresholds["shared_threshold"].iloc[0])
    saved = json.loads(THRESHOLD.read_text())["threshold"]
    if abs(shared - saved) > 1e-6:  # e.g. RECALL_TARGET changed after train_final.py ran
        print(f"WARNING: shared threshold {shared:.4f} differs from the final model's "
              f"{saved:.4f}; re-run scripts/train_final.py so both use the same settings.")

    cv["model_warn"] = (cv["prob"] >= shared).astype(int)
    cv["site_warn"] = apply_site_thresholds(cv, thresholds, shared, prob_column="prob")
    cv["naive_warn"] = (cv["pm25_today"] > config.PM25_THRESHOLD).astype(int)
    cv_table = disaggregate(cv, {"final model": "model_warn", "naive rule": "naive_warn",
                                 "final model + site thresholds": "site_warn"},
                            split="rolling folds Mar 2024 to Mar 2025")

    preds = preds.copy()
    preds["site_warn"] = apply_site_thresholds(preds, thresholds, shared)
    test_table = disaggregate(preds, {"final model + site thresholds": "site_warn"})
    return thresholds, pd.concat([cv_table, test_table], ignore_index=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mitigation", action="store_true",
                        help="also compute the per-site threshold mitigation (needs data)")
    args = parser.parse_args()
    warnings.filterwarnings("ignore", category=UserWarning)
    config.FIGURES.mkdir(parents=True, exist_ok=True)

    preds = pd.read_csv(PREDICTIONS, parse_dates=["date"])
    table = disaggregate(preds)

    if args.mitigation:
        from src.experiment import load_splits

        thresholds, extra = mitigation(preds, load_splits())
        thresholds.round(4).to_csv(REPORTS / "fairness_site_thresholds.csv", index=False)
        table = pd.concat([table, extra], ignore_index=True)
        print(thresholds.round(3).to_string(index=False))

    table = add_unscored_bad_days(table, pd.read_csv(SPLIT_SUMMARY))
    table.round(4).to_csv(REPORTS / "fairness_by_site.csv", index=False)
    show = table.loc[table["period"] == "all",
                     ["split", "site", "method", "positives", "unscored_positives", "caught",
                      "recall", "recall_all_bad_days", "precision",
                      "few_positives", "much_worse_recall"]]
    print(show.round(3).to_string(index=False))

    completeness = pd.read_csv(COMPLETENESS)
    sites = pd.read_csv(config.SITES_FILE) if config.SITES_FILE.exists() else None
    sensors = sensor_summary(completeness, sites)
    sensors.round(3).to_csv(REPORTS / "sensor_coverage.csv", index=False)
    coverage_figure(completeness, config.FIGURES / "fairness_sensor_coverage.png")
    positions_figure(sorted(preds["site"].unique()), sensors,
                     config.FIGURES / "fairness_sensor_positions.png")

    a, b = (parse_position(s) for s in sorted(preds["site"].unique())[:2])
    print(f"Distance between the two modelled sites: {haversine_km(*a, *b):.1f} km")
    print("Wrote reports/fairness_by_site.csv, reports/sensor_coverage.csv and two figures"
          + (" plus reports/fairness_site_thresholds.csv" if args.mitigation else "")
          + "; positions of unmodelled sensors need data/processed/sites.csv"
          * (sites is None))


if __name__ == "__main__":
    main()
