"""Exploratory data audit (5 Dec 2026): why does the model catch about 60% of bad days?

Describes the data; changes no model, line or rule. Writes reports/data_audit/*.csv.
Needs data/raw (monthly sensors.AFRICA files) and, for the Breathe Accra yardstick,
data/raw/openaq. Write-up: docs/data_audit.md.
"""

from __future__ import annotations

import argparse
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.data import build_daily_file
from src.labels import make_next_day_label
from src.outside_check import daily_from_openaq

SITES = ["5.568_-0.206", "5.651_-0.186"]
NORTH = "5.651_-0.186"
BAND = (25, 45)  # "near the line": within 10 of 35


def season(dates: pd.Series) -> np.ndarray:
    """Season starting 1 September, named by its first year (2025 = 2025/26)."""
    return np.where(dates.dt.month >= 9, dates.dt.year, dates.dt.year - 1)


def seasons_table(daily: pd.DataFrame) -> pd.DataFrame:
    l = make_next_day_label(daily[daily.site.isin(SITES)])
    l = l[l.label.notna() & l.pm25_to_cutoff.notna()].copy()
    l["label"] = l.label.astype(int)
    l["today_bad"] = l.pm25_to_cutoff > config.PM25_THRESHOLD
    l["season"] = season(l.date)
    l["harmattan"] = l.date.dt.month.isin(config.HARMATTAN_MONTHS)
    rows = []
    for (s, site), g in l.groupby(["season", "site"]):
        bad = g[g.label == 1]
        h = g[g.harmattan]
        rows.append({
            "season": s, "site": site, "evenings": len(g), "bad_days": len(bad),
            "bad_share": g.label.mean(), "harmattan_evenings": len(h),
            "harmattan_bad_share": h.label.mean() if len(h) else np.nan,
            "bad_after_clean_today": int((~bad.today_bad).sum()),
            "bad_days_35_to_45": int(bad.pm25_target.between(35, 45).sum()),
            "bad_today_and_tomorrow": int((g.today_bad & (g.label == 1)).sum()),
            "bad_today": int(g.today_bad.sum()),
            "corr_log_today_tomorrow": np.corrcoef(np.log(g.pm25_to_cutoff.clip(1)),
                                                   np.log(g.pm25_target.clip(1)))[0, 1],
        })
    return pd.DataFrame(rows)


def sensor_agreement(per_sensor: pd.DataFrame, sites: pd.DataFrame) -> pd.DataFrame:
    """Pairs of sensors at the north spot, same day: how often on opposite sides of 35."""
    north = sites.loc[sites.colocation_group == NORTH, "site"].astype(str)
    w = per_sensor[per_sensor.site.astype(str).isin(north)].pivot_table(
        index="date", columns="site", values="pm25_mean")
    pairs = []
    for a, b in itertools.combinations(w.columns, 2):
        x = w[[a, b]].dropna()
        pairs.append(pd.DataFrame({"mean": x.mean(axis=1), "abs_diff": (x[a] - x[b]).abs(),
                                   "opposite": (x[a] > 35) != (x[b] > 35)}))
    p = pd.concat(pairs)
    near = p[p["mean"].between(*BAND)]
    return pd.DataFrame([
        {"subset": "all pair-days", "pair_days": len(p), "opposite_sides": int(p.opposite.sum()),
         "share": p.opposite.mean(), "median_abs_diff": p.abs_diff.median()},
        {"subset": "pair mean 25 to 45", "pair_days": len(near), "opposite_sides": int(near.opposite.sum()),
         "share": near.opposite.mean(), "median_abs_diff": near.abs_diff.median()},
    ])


def independent(daily: pd.DataFrame, breathe: pd.DataFrame | None) -> pd.DataFrame:
    """Harmattan by season: Breathe Accra network, our sites against its daily median, CAMS."""
    rows = []
    exo = pd.read_csv(config.EXOGENOUS_FILE, parse_dates=["date"])
    j = daily.merge(exo[["site", "date", "cams_pm25"]], on=["site", "date"])
    j = j[j.site.isin(SITES) & j.date.dt.month.isin(config.HARMATTAN_MONTHS)].dropna(
        subset=["pm25_mean", "cams_pm25"])
    for (s, site), g in j.groupby([season(j.date), "site"]):
        rows.append({"source": "CAMS (model)", "season": s, "site": site, "days": len(g),
                     "mean": g.cams_pm25.mean(), "ours_mean": g.pm25_mean.mean()})
    if breathe is not None:
        b = breathe.dropna(subset=["pm25_mean"])
        hb = b[b.date.dt.month.isin(config.HARMATTAN_MONTHS)]
        for s, g in hb.groupby(season(hb.date)):
            per_site = g.groupby("site").pm25_mean.mean()
            rows.append({"source": "Breathe Accra, 15 sites", "season": s, "site": "all",
                         "days": len(g), "mean": g.pm25_mean.mean(),
                         "share_above_35": (g.pm25_mean > 35).mean(), "sites": len(per_site)})
        net = b.groupby("date").pm25_mean.median().rename("network")
        for site in SITES:
            x = daily[daily.site == site].set_index("date").pm25_mean.dropna().to_frame("ours").join(net, how="inner")
            x = x[x.index.month.isin(config.HARMATTAN_MONTHS)]
            for s, g in x.groupby(season(x.index.to_series())):
                rows.append({"source": "ours vs Breathe daily median", "season": s, "site": site,
                             "days": len(g), "mean": g.network.mean(), "ours_mean": g.ours.mean(),
                             "ratio_ours_to_network": g.ours.mean() / g.network.mean(),
                             "correlation": g.ours.corr(g.network)})
        lower = hb.groupby(["site", season(hb.date)]).pm25_mean.mean().unstack()
        rows.append({"source": "Breathe sites lower in 2025/26 than 2024/25", "season": 2025,
                     "site": "all", "days": np.nan, "sites": int((lower[2025] < lower[2024]).sum())})
    return pd.DataFrame(rows)


def test_misses(daily: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The test season's bad days from reports/test_predictions.csv (no new scoring)."""
    p = pd.read_csv(config.ROOT / "reports" / "test_predictions.csv", parse_dates=["date"])
    t = daily[["site", "date", "pm25_mean"]].assign(date=lambda x: x.date - pd.Timedelta(days=1))
    p = p.merge(t.rename(columns={"pm25_mean": "tomorrow"}), on=["site", "date"], how="left")
    bad = p[p.label == 1][["site", "date", "pm25_today", "tomorrow", "model_prob", "model_warn", "naive_warn"]]
    cv = pd.read_csv(config.ROOT / "reports" / "results_cv.csv")
    chosen = cv[cv.model.str.startswith("Logistic regression (C=0.1, class_weight=None) | PM2.5 history")]
    skill = pd.DataFrame([
        {"period": "validation folds (Mar 2024 to Mar 2025)", "rows": int(chosen.rows.iloc[0]),
         "bad_days": int(chosen.positives.iloc[0]), "roc_auc": float(chosen.roc_auc.iloc[0])},
        {"period": "test season 2025/26", "rows": len(p), "bad_days": int(p.label.sum()),
         "roc_auc": roc_auc_score(p.label, p.model_prob)},
    ])
    return bad, skill


def humidity(daily: pd.DataFrame) -> pd.DataFrame:
    exo = pd.read_csv(config.EXOGENOUS_FILE, parse_dates=["date"])
    j = daily.merge(exo[["site", "date", "cams_pm25", "rh_pct"]], on=["site", "date"])
    j = j[j.site.isin(SITES)].dropna(subset=["pm25_mean", "cams_pm25", "rh_pct"])
    j["rh_band"] = pd.cut(j.rh_pct, [0, 70, 80, 90, 100]).astype(str)
    return j.groupby("rh_band").apply(lambda g: pd.Series({
        "days": len(g), "ours_to_cams": g.pm25_mean.mean() / g.cams_pm25.mean(),
        "share_above_35": (g.pm25_mean > 35).mean()})).reset_index()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", default=config.DATA_RAW, type=Path)
    parser.add_argument("--openaq", default=config.OPENAQ_RAW_DIR, type=Path)
    parser.add_argument("--out", default=config.ROOT / "reports" / "data_audit", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    daily = pd.read_csv(config.DAILY_PM25_FILE, parse_dates=["date"])
    paths = [p for p in sorted(args.raw.glob("????-??_sensor_data_archive.csv")) if p.stat().st_size]
    sites_file = args.out / "sites_per_sensor.csv"
    per_sensor = build_daily_file(paths, merge_sites=False, sites_path=sites_file)
    per_sensor["date"] = pd.to_datetime(per_sensor["date"])
    breathe = None
    if args.openaq.exists():
        breathe = daily_from_openaq(sorted(args.openaq.rglob("*.csv.gz")))
        breathe["date"] = pd.to_datetime(breathe["date"])

    seasons_table(daily).round(4).to_csv(args.out / "seasons.csv", index=False)
    sensor_agreement(per_sensor, pd.read_csv(sites_file)).round(4).to_csv(
        args.out / "sensor_agreement.csv", index=False)
    independent(daily, breathe).round(4).to_csv(args.out / "independent_harmattan.csv", index=False)
    bad, skill = test_misses(daily)
    bad.round(4).to_csv(args.out / "test_bad_days.csv", index=False, date_format="%Y-%m-%d")
    skill.round(4).to_csv(args.out / "ranking_skill.csv", index=False)
    humidity(daily).round(4).to_csv(args.out / "humidity.csv", index=False)
    for f in sorted(args.out.glob("*.csv")):
        print(f"\n== {f.name} ==\n{pd.read_csv(f).to_string(index=False)}" if f.name != "test_bad_days.csv"
              else f"\n== {f.name}: {len(pd.read_csv(f))} rows ==")


if __name__ == "__main__":
    main()
