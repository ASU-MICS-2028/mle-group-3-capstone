"""Exploratory plots for the cleaned daily PM2.5 table."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src import config


def load_daily(path: str | Path | None = None) -> pd.DataFrame:
    """Load the shared daily PM2.5 file and validate its plotting columns."""
    source = Path(path) if path is not None else config.DATA_PROCESSED / "daily_pm25.csv"
    frame = pd.read_csv(source, parse_dates=["date"])
    required = {"site", "date", "pm25_mean"}
    missing = required.difference(frame.columns)
    if missing:
        raise ValueError(f"{source} is missing columns: {sorted(missing)}")
    return frame


def make_next_day_pairs(daily: pd.DataFrame) -> pd.DataFrame:
    """Match D and D+1 means within each site, requiring adjacent calendar dates."""
    usable = daily.loc[daily["pm25_mean"].notna(), ["site", "date", "pm25_mean"]].copy()
    usable["date"] = pd.to_datetime(usable["date"])
    usable = usable.sort_values(["site", "date"])
    usable["next_date"] = usable.groupby("site")["date"].shift(-1)
    usable["pm25_tomorrow"] = usable.groupby("site")["pm25_mean"].shift(-1)
    adjacent = usable["next_date"] == usable["date"] + pd.Timedelta(days=1)
    result = usable.loc[adjacent, ["site", "date", "pm25_mean", "pm25_tomorrow"]]
    return result.rename(columns={"pm25_mean": "pm25_today"}).reset_index(drop=True)


def create_eda_figures(
    daily: pd.DataFrame,
    output_dir: str | Path | None = None,
) -> list[tuple[str, plt.Figure]]:
    """Create and save the six required exploratory charts."""
    figures_dir = Path(output_dir) if output_dir is not None else config.FIGURES
    figures_dir.mkdir(parents=True, exist_ok=True)
    frame = daily.copy()
    frame["date"] = pd.to_datetime(frame["date"])
    frame["pm25_mean"] = pd.to_numeric(frame["pm25_mean"], errors="coerce")
    usable = frame.loc[frame["pm25_mean"].notna()].copy()
    if usable.empty:
        raise ValueError("No usable daily PM2.5 values are available for EDA")
    usable["unhealthy"] = usable["pm25_mean"] > config.UNHEALTHY_PM25_THRESHOLD
    usable["month"] = usable["date"].dt.strftime("%Y-%m")
    usable["period"] = np.where(
        usable["date"].dt.month.isin(config.HARMATTAN_MONTHS),
        "Harmattan (Nov–Feb)",
        "Other months",
    )
    results: list[tuple[str, plt.Figure]] = []

    def save(name: str, figure: plt.Figure) -> None:
        figure.text(
            0.01,
            0.005,
            "Source: notebooks/01_eda.ipynb via src/eda.py; data/processed/daily_pm25.csv",
            fontsize=7,
        )
        figure.tight_layout(rect=(0, 0.03, 1, 1))
        figure.savefig(figures_dir / f"{name}.png", dpi=160, bbox_inches="tight")
        results.append((name, figure))

    # 1. Site-by-date coverage heatmap. White cells have no accepted daily mean.
    dates = pd.date_range(frame["date"].min(), frame["date"].max(), freq="D")
    coverage = frame.pivot_table(
        index="site", columns="date", values="pm25_mean", aggfunc="mean"
    )
    coverage = coverage.reindex(columns=dates)
    fig, ax = plt.subplots(figsize=(15, max(3, 0.7 * len(coverage.index))))
    ax.imshow(coverage.notna().to_numpy(), aspect="auto", interpolation="nearest", cmap="Blues")
    tick_positions = np.arange(0, len(dates), max(1, len(dates) // 12))
    ax.set_xticks(
        tick_positions,
        [dates[i].strftime("%Y-%m") for i in tick_positions],
        rotation=45,
        ha="right",
    )
    ax.set_yticks(np.arange(len(coverage.index)), [str(site) for site in coverage.index])
    ax.set_title("Accepted daily PM2.5 coverage by site and date")
    ax.set_xlabel("Accra local date")
    ax.set_ylabel("Sensor site")
    save("01_missing_days", fig)

    # 2. Daily PM2.5 distribution.
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.hist(usable["pm25_mean"], bins=40, color="#4472C4", edgecolor="white")
    ax.axvline(
        config.UNHEALTHY_PM25_THRESHOLD,
        color="#C00000",
        linestyle="--",
        label="35 µg/m³ threshold",
    )
    ax.set_title("Distribution of accepted daily PM2.5 means")
    ax.set_xlabel("Daily mean PM2.5 (µg/m³)")
    ax.set_ylabel("Site-days")
    ax.legend()
    save("02_daily_pm25_distribution", fig)

    # 3. Class balance overall and by site.
    site_share = usable.groupby("site")["unhealthy"].mean().sort_index()
    fig, ax = plt.subplots(figsize=(8, 5))
    site_labels = [
        f"{site}\n(n={int(count)})"
        for site, count in usable.groupby("site").size().reindex(site_share.index).items()
    ]
    ax.bar(site_labels, site_share.to_numpy(), color="#70AD47")
    ax.axhline(
        usable["unhealthy"].mean(),
        color="#4472C4",
        linestyle="--",
        label="All accepted site-days",
    )
    ax.set_ylim(0, 1)
    ax.set_title("Share of accepted days above 35 µg/m³")
    ax.set_xlabel("Sensor site")
    ax.set_ylabel("Share of days above threshold")
    ax.legend()
    save("03_unhealthy_share_by_site", fig)

    # 4. Class balance over calendar months, with one line per site.
    # Plot against real month dates (not text labels, which matplotlib orders by
    # first appearance) and leave empty months blank so lines break across gaps.
    monthly = usable.groupby(["month", "site"], as_index=False)["unhealthy"].mean()
    monthly["month_start"] = pd.to_datetime(monthly["month"])
    all_months = pd.date_range(
        monthly["month_start"].min(), monthly["month_start"].max(), freq="MS"
    )
    fig, ax = plt.subplots(figsize=(12, 5))
    for site, site_rows in monthly.groupby("site"):
        series = site_rows.set_index("month_start")["unhealthy"].reindex(all_months)
        ax.plot(series.index, series.to_numpy(), marker="o", label=str(site))
    ax.set_ylim(0, 1)
    ax.set_title("Share of accepted days above 35 µg/m³ by month and site")
    ax.set_xlabel("Month")
    ax.set_ylabel("Share of days above threshold")
    ax.tick_params(axis="x", rotation=45)
    ax.legend(title="Site")
    save("04_unhealthy_share_by_month", fig)

    # 5. Harmattan and other months, as distributions rather than a causal claim.
    fig, ax = plt.subplots(figsize=(8, 5))
    periods = ["Harmattan (Nov–Feb)", "Other months"]
    values = [usable.loc[usable["period"] == period, "pm25_mean"].to_numpy() for period in periods]
    ax.boxplot(values, showfliers=False)
    period_labels = [
        f"{period}\n(n={len(values[index])})" for index, period in enumerate(periods)
    ]
    ax.set_xticks([1, 2], period_labels)
    ax.set_title("Daily PM2.5 during Harmattan months and other months")
    ax.set_ylabel("Daily mean PM2.5 (µg/m³)")
    save("05_harmattan_comparison", fig)

    # 6. Persistence baseline diagnostic using only adjacent dates.
    pairs = make_next_day_pairs(usable)
    fig, ax = plt.subplots(figsize=(7, 7))
    ax.scatter(pairs["pm25_today"], pairs["pm25_tomorrow"], alpha=0.45, s=18)
    if not pairs.empty:
        upper = max(pairs["pm25_today"].max(), pairs["pm25_tomorrow"].max())
        ax.plot([0, upper], [0, upper], color="#C00000", linestyle="--", label="Tomorrow = today")
        ax.set_xlim(left=0, right=upper)
        ax.set_ylim(bottom=0, top=upper)
    ax.set_title("Adjacent-day PM2.5 persistence")
    ax.set_xlabel("Day D mean PM2.5 (µg/m³)")
    ax.set_ylabel("Day D+1 mean PM2.5 (µg/m³)")
    ax.text(
        0.02,
        0.98,
        f"Adjacent site-day pairs: {len(pairs)}",
        transform=ax.transAxes,
        va="top",
    )
    if not pairs.empty:
        ax.legend()
    save("06_adjacent_day_scatter", fig)
    return results
