"""Final model: choose the threshold, refit, score the test season, save (M6).

Order matters and is fixed in advance:

1. The model and its settings come from M5 (``reports/selected_model.json``).
2. The probability threshold is chosen on M5's pooled out-of-sample predictions
   (validation folds only) to reach ``config.RECALL_TARGET``.
3. The model is refitted on every labelled day before the test season.
4. The test season is scored for the model and the naive rule. Nothing is re-tuned
   from it. (The plan was one score; in the end it was looked at more than once, and
   each later look is labelled as such.)
5. The fitted Pipeline and its metadata are saved in the format ``src/predict.py``
   expects.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src import config
from src.evaluate import (
    block_bootstrap_ci,
    brier_skill,
    change_day_metrics,
    ranking_metrics,
    threshold_for_recall,
    threshold_metrics,
)
from src.models import climatology_probability, naive_rule_score
from src.tuning import Candidate, monthly_folds, out_of_sample

SELECTED_FILE = config.ROOT / "reports" / "selected_model.json"
MODEL_FILE = config.MODELS / "final_model.joblib"
META_FILE = config.MODELS / "final_model.json"


def load_selected(path: Path = SELECTED_FILE) -> Candidate:
    chosen = json.loads(Path(path).read_text())
    return Candidate(chosen["family"], ast.literal_eval(chosen["params"]), chosen["feature_set"])


def choose_threshold(
    candidate: Candidate, tuning: pd.DataFrame, recall_target: float = config.RECALL_TARGET
) -> dict:
    """Threshold reaching ``recall_target`` on pooled validation-fold predictions."""
    preds = out_of_sample(candidate, tuning, monthly_folds(tuning))
    y, prob = preds["label"].astype(int).to_numpy(), preds["prob"].to_numpy()
    cut = threshold_for_recall(y, prob, recall_target)
    at_cut = threshold_metrics(y, prob >= cut)
    return {"threshold": float(cut), "recall_target": recall_target,
            "cv_recall": at_cut["recall"], "cv_precision": at_cut["precision"],
            "cv_warning_rate": at_cut["warning_rate"], "cv_rows": len(preds)}


def fit_final(candidate: Candidate, tuning: pd.DataFrame):
    return candidate.build().fit(tuning[candidate.features], tuning["label"].astype(int))


def _metrics(y, warn, prob, score, persistence, climatology, today) -> dict:
    out = {"rows": len(y), "positives": int(np.sum(y))}
    out.update(threshold_metrics(y, warn))
    out.update(ranking_metrics(y, score))
    out["brier"] = float(np.mean((np.clip(prob, 0, 1) - y) ** 2))
    out["bss_vs_persistence"] = brier_skill(y, prob, persistence)
    out["bss_vs_climatology"] = brier_skill(y, prob, climatology)
    out.update(change_day_metrics(y, warn, today))
    return out


def score_test(model, candidate: Candidate, threshold: float, tuning: pd.DataFrame,
               test: pd.DataFrame) -> pd.DataFrame:
    """Per-row test predictions for the model and the naive rule (scored rows only)."""
    rows = test.loc[test["pm25_today"].notna()].reset_index(drop=True)
    out = rows[["site", "date", "label", "pm25_today"]].copy()
    out["label"] = out["label"].astype(int)
    out["model_prob"] = model.predict_proba(rows[candidate.features])[:, 1]
    out["model_warn"] = (out["model_prob"] >= threshold).astype(int)
    out["naive_score"] = naive_rule_score(rows).to_numpy()
    out["naive_warn"] = (out["naive_score"] > config.PM25_THRESHOLD).astype(int)
    out["climatology"] = climatology_probability(tuning, rows).to_numpy()
    out["harmattan"] = out["date"].dt.month.isin(config.HARMATTAN_MONTHS)
    return out


def season_results(preds: pd.DataFrame) -> pd.DataFrame:
    """Model and naive rule on the whole test season, by site and by Harmattan/other."""
    groups = [("all", preds)]
    groups += [(f"site {s}", g) for s, g in preds.groupby("site")]
    groups += [("Harmattan months" if h else "other months", g) for h, g in preds.groupby("harmattan")]
    records = []
    for name, g in groups:
        y = g["label"].to_numpy()
        pers = g["naive_warn"].to_numpy().astype(float)
        common = dict(persistence=pers, climatology=g["climatology"].to_numpy(),
                      today=g["pm25_today"].to_numpy())
        records.append({"subset": name, "method": "final model",
                        **_metrics(y, g["model_warn"].to_numpy(), g["model_prob"].to_numpy(),
                                   g["model_prob"].to_numpy(), **common)})
        records.append({"subset": name, "method": "naive rule",
                        **_metrics(y, g["naive_warn"].to_numpy(), pers,
                                   g["naive_score"].to_numpy(), **common)})
    return pd.DataFrame(records)


def season_intervals(preds: pd.DataFrame, n_boot: int = 2000) -> pd.DataFrame:
    """95% week-block bootstrap intervals on the test season, and paired differences."""
    def rec(col):
        return lambda s: threshold_metrics(s["label"], s[col])["recall"]

    def prec(col):
        return lambda s: threshold_metrics(s["label"], s[col])["precision"]

    def prauc(col):
        return lambda s: ranking_metrics(s["label"], s[col])["pr_auc"]

    def bss(s):
        return brier_skill(s["label"].to_numpy(), s["model_prob"].to_numpy(),
                           s["naive_warn"].to_numpy().astype(float))

    specs = {
        ("final model", "recall"): rec("model_warn"),
        ("final model", "precision"): prec("model_warn"),
        ("final model", "pr_auc"): prauc("model_prob"),
        ("naive rule", "recall"): rec("naive_warn"),
        ("naive rule", "precision"): prec("naive_warn"),
        ("naive rule", "pr_auc"): prauc("naive_score"),
        ("model − naive", "recall"): lambda s: rec("model_warn")(s) - rec("naive_warn")(s),
        ("model − naive", "precision"): lambda s: prec("model_warn")(s) - prec("naive_warn")(s),
        ("model − naive", "pr_auc"): lambda s: prauc("model_prob")(s) - prauc("naive_score")(s),
        ("final model", "bss_vs_persistence"): bss,
    }
    rows = []
    for (method, metric), fn in specs.items():
        est, low, high = block_bootstrap_ci(preds, fn, n_boot=n_boot)
        rows.append({"method": method, "metric": metric, "estimate": est,
                     "ci_low": low, "ci_high": high})
    return pd.DataFrame(rows)


def save_model(model, candidate: Candidate, threshold_info: dict, tuning: pd.DataFrame,
               model_file: Path = MODEL_FILE, meta_file: Path = META_FILE) -> dict:
    """Save the Pipeline and the metadata ``src/predict.py`` reads."""
    model_file.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_file)
    meta = {
        "name": candidate.family,
        "threshold": round(threshold_info["threshold"], 4),
        "features": candidate.features,
        "trained_on": f"{tuning['date'].min():%Y-%m-%d} to {tuning['date'].max():%Y-%m-%d}",
        "params": candidate.params,
        "feature_set": candidate.feature_set,
        "recall_target": threshold_info["recall_target"],
        "decision_hour": config.DECISION_HOUR,
        "pm25_threshold": config.PM25_THRESHOLD,
    }
    meta_file.write_text(json.dumps(meta, indent=2, default=str))
    return meta


REPORTS = config.ROOT / "reports"


def run_final(splits: dict[str, pd.DataFrame], n_boot: int = 2000) -> dict:
    """Do steps 1-5 and write the reports. Returns everything the notebook shows."""
    tuning = pd.concat([splits["train"], splits["validation"]], ignore_index=True)
    candidate = load_selected()
    threshold_info = choose_threshold(candidate, tuning)
    model = fit_final(candidate, tuning)
    meta = save_model(model, candidate, threshold_info, tuning)

    preds = score_test(model, candidate, threshold_info["threshold"], tuning, splits["test"])
    results = season_results(preds)
    intervals = season_intervals(preds, n_boot=n_boot)

    REPORTS.mkdir(exist_ok=True)
    results.round(4).to_csv(REPORTS / "results_final.csv", index=False)
    intervals.round(4).to_csv(REPORTS / "results_final_ci.csv", index=False)
    preds.to_csv(REPORTS / "test_predictions.csv", index=False, date_format="%Y-%m-%d")
    (REPORTS / "final_threshold.json").write_text(json.dumps(threshold_info, indent=2))
    coefficients = None
    final_step = model[-1]
    if hasattr(final_step, "coef_"):
        names = model[:-1].get_feature_names_out(candidate.features)
        coefficients = (pd.DataFrame({"feature": names, "coefficient": final_step.coef_[0]})
                        .sort_values("coefficient", key=abs, ascending=False))
        coefficients.round(4).to_csv(REPORTS / "final_model_coefficients.csv", index=False)
    return {"candidate": candidate, "threshold": threshold_info, "meta": meta,
            "predictions": preds, "results": results, "intervals": intervals,
            "coefficients": coefficients}
