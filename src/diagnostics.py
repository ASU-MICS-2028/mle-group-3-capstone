"""Diagnostic charts for the final model (M7).

All charts use the test season's predictions (``reports/test_predictions.csv``,
written by M6) unless stated. Colours follow one rule throughout: the final model is
always blue, the naive rule always orange, validation-fold results aqua; identity is
also given by labels, never by colour alone. Text uses the ink colours, not series
colours. Each figure cites the code that made it.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.inspection import permutation_importance
from sklearn.metrics import confusion_matrix, precision_recall_curve

from src import config

MODEL_COLOR = "#257de0"     # categorical slot 1 (blue)
NAIVE_COLOR = "#f47230"     # categorical slot 2 (orange)
VALID_COLOR = "#00b894"     # categorical slot 3 (aqua)
INK = "#191919"
INK_2 = "#666666"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
SHADE = "#f3f3f3"
SEQ_BLUES = ["#ffffff", "#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac"]
SOURCE = "Source: notebooks/06_diagnostics.ipynb via src/diagnostics.py; reports/test_predictions.csv"


def _style(ax, grid_axis: str = "y") -> None:
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(AXIS)
    ax.tick_params(colors=INK_2, labelsize=9)
    ax.xaxis.label.set_color(INK_2)
    ax.yaxis.label.set_color(INK_2)
    if grid_axis:
        ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)


def _finish(fig, path: Path | None, source: str = SOURCE) -> None:
    fig.text(0.01, 0.005, source, fontsize=7, color=INK_2, ha="left", va="bottom")
    if path is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=200, bbox_inches="tight", facecolor="white")


def _title(ax, title: str, subtitle: str = "") -> None:
    ax.set_title(title, loc="left", fontsize=12, color=INK, pad=18 if subtitle else 8)
    if subtitle:
        ax.text(0, 1.02, subtitle, transform=ax.transAxes, fontsize=9, color=INK_2)


# 1. Precision-recall curve ----------------------------------------------------

def pr_curve(preds: pd.DataFrame, threshold: float, path: Path | None = None):
    y = preds["label"].astype(int)
    fig, ax = plt.subplots(figsize=(6.4, 5))
    p_m, r_m, t_m = precision_recall_curve(y, preds["model_prob"])
    p_n, r_n, _ = precision_recall_curve(y, preds["naive_score"])
    ax.plot(r_n, p_n, color=NAIVE_COLOR, linewidth=2, label="Naive rule (ranked by today's PM2.5)")
    ax.plot(r_m, p_m, color=MODEL_COLOR, linewidth=2, label="Final model")
    # Operating points actually used.
    model_warn = preds["model_prob"] >= threshold
    naive_warn = preds["naive_warn"].astype(bool)
    for warn, color, text, offset in [
        (model_warn, MODEL_COLOR, f"Model at threshold {threshold:.4f}", (10, 8)),
        (naive_warn, NAIVE_COLOR, "Naive rule: warn if today > 35", (-175, -42)),
    ]:
        rec = (warn & (y == 1)).sum() / max((y == 1).sum(), 1)
        prec = (warn & (y == 1)).sum() / max(warn.sum(), 1)
        ax.scatter([rec], [prec], s=70, color=color, edgecolor="white", linewidth=2, zorder=5)
        ax.annotate(f"{text}\nrecall {rec:.2f}, precision {prec:.2f}", (rec, prec),
                    textcoords="offset points", xytext=offset, fontsize=8, color=INK,
                    arrowprops={"arrowstyle": "-", "color": INK_2, "linewidth": 0.8,
                                "shrinkA": 2, "shrinkB": 5})
    base = y.mean()
    ax.axhline(base, color=AXIS, linewidth=1, linestyle="--")
    ax.text(1.0, base + 0.015, f"share of unhealthy days ({base:.0%})", fontsize=8,
            color=INK_2, ha="right")
    ax.set_xlim(0, 1.02)
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("Recall (share of unhealthy days warned about)")
    ax.set_ylabel("Precision (share of warnings that were right)")
    _style(ax, "both")
    ax.legend(frameon=False, fontsize=8, loc="lower left", bbox_to_anchor=(0.0, 0.14),
              labelcolor=INK)
    _title(ax, "Precision–recall on the test season (2025/26)",
           f"{len(preds)} site-days, {int(y.sum())} unhealthy; dots mark the warnings actually issued")
    _finish(fig, path)
    return fig


# 2. Confusion matrices ---------------------------------------------------------

def confusion_matrices(preds: pd.DataFrame, path: Path | None = None):
    y = preds["label"].astype(int)
    fig, axes = plt.subplots(1, 2, figsize=(8.6, 3.9))
    from matplotlib.colors import LinearSegmentedColormap

    cmap = LinearSegmentedColormap.from_list("blues", SEQ_BLUES)
    for ax, (name, col) in zip(axes, [("Final model", "model_warn"), ("Naive rule", "naive_warn")]):
        cm = confusion_matrix(y, preds[col].astype(int), labels=[0, 1])
        ax.imshow(cm, cmap=cmap, vmin=0, vmax=cm.max())
        names = [["Correctly safe", "False alarm"], ["Missed bad day", "Correct warning"]]
        for i in range(2):
            for j in range(2):
                dark = cm[i, j] > cm.max() * 0.55
                ax.text(j, i, f"{cm[i, j]}\n{names[i][j]}", ha="center", va="center", fontsize=9,
                        color="white" if dark else INK)
        ax.set_xticks([0, 1], ["Said safe", "Warned"])
        ax.set_yticks([0, 1], ["Was clean", "Was unhealthy"])
        ax.tick_params(colors=INK_2, labelsize=9, length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_title(name, loc="left", fontsize=11, color=INK)
    fig.suptitle("What happened on each scored test-season day (days with a reading before 18:00)", x=0.01, ha="left", fontsize=12,
                 color=INK, y=1.02)
    fig.tight_layout()
    _finish(fig, path)
    return fig


# 3. Calibration ---------------------------------------------------------------

def calibration(preds: pd.DataFrame, valid_preds: pd.DataFrame | None = None,
                path: Path | None = None, n_bins: int = 8):
    fig, ax = plt.subplots(figsize=(6.2, 5))
    ax.plot([0, 1], [0, 1], color=AXIS, linewidth=1, linestyle="--")
    ax.text(0.36, 0.43, "perfectly calibrated", rotation=40, fontsize=8, color=INK_2)
    series = [("Test season 2025/26", preds["label"], preds["model_prob"], MODEL_COLOR)]
    if valid_preds is not None:
        series.insert(0, ("Validation folds (Mar 2024–Mar 2025)", valid_preds["label"],
                          valid_preds["prob"], VALID_COLOR))
    for name, y, prob, color in series:
        frac, mean = calibration_curve(y.astype(int), prob, n_bins=n_bins, strategy="quantile")
        ax.plot(mean, frac, color=color, linewidth=2, marker="o", markersize=7,
                markeredgecolor="white", markeredgewidth=1.5, label=name)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Predicted chance of an unhealthy day")
    ax.set_ylabel("Share of those days that were unhealthy")
    _style(ax, "both")
    ax.legend(frameon=False, fontsize=8, loc="upper left", labelcolor=INK)
    _title(ax, "Are the model's chances honest?",
           f"Days grouped into {n_bins} equal-sized bins by predicted chance")
    _finish(fig, path)
    return fig


# 4. Permutation importance -----------------------------------------------------

def permutation_importances(model, rows: pd.DataFrame, features: list[str],
                            n_repeats: int = 50) -> pd.DataFrame:
    """Drop in PR-AUC when each input is shuffled (on the given rows)."""
    result = permutation_importance(
        model, rows[features], rows["label"].astype(int), scoring="average_precision",
        n_repeats=n_repeats, random_state=config.SEED,
    )
    return (pd.DataFrame({"feature": features, "importance": result.importances_mean,
                          "std": result.importances_std})
            .sort_values("importance", ascending=True).reset_index(drop=True))


LABELS = {
    "pm25_today": "Today so far (before 18:00)", "pm25_last6h": "Last 6 hours before 18:00",
    "pm25_peak_hour": "Highest hour today", "pm25_yesterday": "Yesterday's mean",
    "pm25_change_1d": "Change since yesterday", "pm25_mean_3d": "3-day mean",
    "pm25_mean_7d": "7-day mean", "days_above_7d": "Unhealthy days, past week",
}


def importance_chart(importances: pd.DataFrame, path: Path | None = None):
    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    names = [LABELS.get(f, f) for f in importances["feature"]]
    ax.barh(names, importances["importance"], color=MODEL_COLOR, height=0.6,
            xerr=importances["std"], error_kw={"ecolor": INK_2, "elinewidth": 1, "capsize": 2})
    ax.axvline(0, color=AXIS, linewidth=1)
    ax.set_xlabel("Drop in PR-AUC when the input is shuffled")
    _style(ax, "x")
    _title(ax, "Which inputs the model relies on",
           "Test season; bars show the mean of 50 shuffles, lines one standard deviation")
    fig.subplots_adjust(bottom=0.24)
    fig.text(0.01, 0.055, "Related inputs share credit: shuffling one leaves the others to carry it.",
             fontsize=8, color=INK_2)
    _finish(fig, path)
    return fig


# 5. Errors by month ------------------------------------------------------------

def errors_by_month(preds: pd.DataFrame, path: Path | None = None):
    frame = preds.assign(month=preds["date"].dt.to_period("M"))
    y = frame["label"].astype(int)
    for name, col in [("model", "model_warn"), ("naive", "naive_warn")]:
        frame[f"{name}_missed"] = ((y == 1) & (frame[col] == 0)).astype(int)
        frame[f"{name}_false"] = ((y == 0) & (frame[col] == 1)).astype(int)
    monthly = frame.groupby("month")[["model_missed", "naive_missed", "model_false",
                                      "naive_false"]].sum()
    months = monthly.index.to_timestamp()
    x = np.arange(len(months))
    fig, axes = plt.subplots(2, 1, figsize=(9, 5.6), sharex=True)
    width = 0.38
    for ax, kind, title in [(axes[0], "missed", "Missed unhealthy days"),
                            (axes[1], "false", "False alarms")]:
        harm = np.isin(months.month, config.HARMATTAN_MONTHS)
        for i in np.where(harm)[0]:
            ax.axvspan(i - 0.5, i + 0.5, color=SHADE, zorder=0)
        ax.bar(x - width / 2 - 0.01, monthly[f"model_{kind}"], width, color=MODEL_COLOR,
               label="Final model")
        ax.bar(x + width / 2 + 0.01, monthly[f"naive_{kind}"], width, color=NAIVE_COLOR,
               label="Naive rule")
        ax.set_ylabel("Days")
        _style(ax, "y")
        ax.set_title(title, loc="left", fontsize=11, color=INK)
    axes[0].legend(frameon=False, fontsize=8, loc="upper right", labelcolor=INK)
    axes[1].set_xticks(x, [m.strftime("%b\n%Y") if m.month in (1, 10) or i == 0 else m.strftime("%b")
                           for i, m in enumerate(months)])
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.text(0.01, 0.995, "Where the errors fall, month by month (test season)", fontsize=12,
             color=INK, va="top")
    fig.text(0.01, 0.955, "Harmattan months (Nov–Feb) shaded grey", fontsize=9, color=INK_2,
             va="top")
    _finish(fig, path)
    return fig


# 6. Timeline at one site --------------------------------------------------------

def timeline(preds: pd.DataFrame, daily: pd.DataFrame, site: str, threshold: float,
             start: str, end: str, path: Path | None = None):
    """Top: tomorrow's actual PM2.5. Bottom: the model's chance, with warnings issued."""
    rows = preds.loc[(preds["site"] == site) & preds["date"].between(start, end)].copy()
    rows["target_date"] = rows["date"] + pd.Timedelta(days=1)
    actual = daily.loc[daily["site"] == site, ["date", "pm25_mean"]].copy()
    actual["date"] = pd.to_datetime(actual["date"])
    rows = rows.merge(actual.rename(columns={"date": "target_date", "pm25_mean": "tomorrow"}),
                      on="target_date", how="left")
    # Complete daily calendar so lines break at missing days instead of bridging them.
    line = rows.set_index("target_date")[["tomorrow", "model_prob"]].asfreq("D")
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(9.5, 5.6), sharex=True,
                                      gridspec_kw={"height_ratios": [1.1, 1]})
    top.plot(line.index, line["tomorrow"], color=INK_2, linewidth=1.6)
    top.axhline(config.PM25_THRESHOLD, color=INK, linewidth=1, linestyle="--")
    top.text(rows["target_date"].min(), config.PM25_THRESHOLD + 2, "35 µg/m³ unhealthy line",
             fontsize=8, color=INK)
    top.set_ylabel("Actual PM2.5 (µg/m³)")
    _style(top, "y")
    top.set_title(f"Tomorrow's air vs the model's chance, site {site}", loc="left",
                  fontsize=12, color=INK)
    bottom.plot(line.index, line["model_prob"], color=MODEL_COLOR, linewidth=2,
                label="Model's chance for that day")
    bottom.axhline(threshold, color=MODEL_COLOR, linewidth=1, linestyle=":")
    bottom.text(rows["target_date"].min(), threshold + 0.03, f"model warns at or above {threshold:.4f}",
                fontsize=8, color=INK)
    naive_days = rows.loc[rows["naive_warn"] == 1, "target_date"]
    bottom.scatter(naive_days, np.full(len(naive_days), -0.06), marker="|", s=60,
                   color=NAIVE_COLOR, label="Naive rule warned")
    bad = rows.loc[rows["label"] == 1, "target_date"]
    bottom.scatter(bad, np.full(len(bad), -0.14), marker="|", s=60, color=INK,
                   label="Day was unhealthy")
    bottom.set_ylim(-0.2, 1.02)
    bottom.set_ylabel("Chance of unhealthy air")
    _style(bottom, "y")
    bottom.xaxis.set_major_formatter(mdates.DateFormatter("%d %b\n%Y"))
    fig.tight_layout(h_pad=3.2)
    bottom.legend(frameon=False, fontsize=8, loc="lower right", bbox_to_anchor=(1.0, 1.0),
                  labelcolor=INK, ncol=3)
    top.text(1.0, -0.02, "Gaps are days with no valid reading.", transform=top.transAxes,
             fontsize=8, color=INK_2, ha="right", va="top")
    _finish(fig, path)
    return fig
