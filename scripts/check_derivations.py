"""Check the two report derivations against scikit-learn on our real data (M8).

Uses the same rows the final model was fitted on (training + validation seasons) and
the same preprocessing (median fill + missing flags + scaling, fitted on those rows).

1. Logistic regression: at the fitted weights, the hand-derived gradient of the
   penalised log-loss is ~0, and agrees with finite differences.
2. Decision tree: an exhaustive Gini search over every feature picks the same root
   split as scikit-learn's tree.

Writes reports/derivation_checks.json; the report's Methods section quotes it.
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

from src import config
from src.derivations import (
    best_split,
    numerical_gradient,
    penalised_log_loss,
    penalised_log_loss_gradient,
)
from src.experiment import load_splits
from src.final import load_selected
from src.models import _imputer

OUT = config.ROOT / "reports" / "derivation_checks.json"


def check_logistic(tuning: pd.DataFrame) -> dict:
    candidate = load_selected()
    C = candidate.params["C"]
    pipe = candidate.build()
    prep = pipe[:-1].fit(tuning[candidate.features])
    X = prep.transform(tuning[candidate.features])
    y = tuning["label"].to_numpy(float)
    names = list(prep.get_feature_names_out(candidate.features))

    # Tight tolerance so "the gradient is zero at the optimum" can be seen clearly.
    fit = LogisticRegression(C=C, class_weight=candidate.params.get("class_weight"),
                             tol=1e-10, max_iter=20_000).fit(X, y)
    w, b = fit.coef_[0], float(fit.intercept_[0])
    grad_w, grad_b = penalised_log_loss_gradient(w, b, X, y, C)
    num_w, num_b = numerical_gradient(w, b, X, y, C)
    rng = np.random.default_rng(config.SEED)
    w_rand = rng.normal(scale=0.5, size=w.shape)
    rand_w, rand_b = penalised_log_loss_gradient(w_rand, 0.0, X, y, C)
    rand_num_w, rand_num_b = numerical_gradient(w_rand, 0.0, X, y, C)

    pipe.fit(tuning[candidate.features], y)  # the pipeline as M6 fits it (default tol)
    return {
        "model": f"Logistic regression, C={C}, class_weight={candidate.params.get('class_weight')}",
        "rows": int(len(y)), "positives": int(y.sum()), "inputs": len(names),
        "objective_at_optimum": round(penalised_log_loss(w, b, X, y, C), 4),
        "max_abs_gradient_at_optimum": float(f"{max(np.abs(grad_w).max(), abs(grad_b)):.2e}"),
        "max_abs_gradient_at_random_weights": round(float(max(np.abs(rand_w).max(), abs(rand_b))), 3),
        "max_gap_formula_vs_finite_differences_random_weights": float(
            f"{max(np.abs(rand_w - rand_num_w).max(), abs(rand_b - rand_num_b)):.2e}"),
        "max_gap_formula_vs_finite_differences_optimum": float(
            f"{max(np.abs(grad_w - num_w).max(), abs(grad_b - num_b)):.2e}"),
        "max_gap_to_m6_pipeline_coefficients": float(
            f"{np.abs(pipe[-1].coef_[0] - w).max():.2e}"),
        "largest_weights": dict(sorted(zip(names, np.round(w, 4).tolist()),
                                       key=lambda kv: -abs(kv[1]))[:3]),
    }


def check_tree(tuning: pd.DataFrame, features: list[str], min_samples_leaf: int = 20) -> dict:
    imputer = _imputer().fit(tuning[features])
    X = imputer.transform(tuning[features])
    names = list(imputer.get_feature_names_out(features))
    y = tuning["label"].to_numpy(float)

    tree = DecisionTreeClassifier(max_depth=1, min_samples_leaf=min_samples_leaf,
                                  random_state=config.SEED).fit(X, y)
    t = tree.tree_
    left, right = t.children_left[0], t.children_right[0]

    by_feature = {name: best_split(X[:, j], y, min_samples_leaf) for j, name in enumerate(names)}
    ours = max(by_feature, key=lambda k: by_feature[k][1])
    runner_up = sorted(by_feature, key=lambda k: -by_feature[k][1])[1]
    left_rows = X[:, names.index(ours)] <= by_feature[ours][0]
    return {
        "model": f"Decision tree root split (Gini, min_samples_leaf={min_samples_leaf}, unweighted)",
        "rows": int(len(y)), "parent_gini": round(float(t.impurity[0]), 4),
        "sklearn": {"feature": names[t.feature[0]], "threshold": round(float(t.threshold[0]), 3)},
        "by_hand": {"feature": ours, "threshold": round(by_feature[ours][0], 3),
                    "impurity_decrease": round(by_feature[ours][1], 4)},
        "same_split": bool(names[t.feature[0]] == ours
                           and np.isclose(t.threshold[0], by_feature[ours][0])),
        "left": {"rows": int(t.n_node_samples[left]), "share_unhealthy": round(float(y[left_rows].mean()), 3),
                 "gini": round(float(t.impurity[left]), 4)},
        "right": {"rows": int(t.n_node_samples[right]), "share_unhealthy": round(float(y[~left_rows].mean()), 3),
                  "gini": round(float(t.impurity[right]), 4)},
        "runner_up": {"feature": runner_up, "threshold": round(by_feature[runner_up][0], 3),
                      "impurity_decrease": round(by_feature[runner_up][1], 4)},
    }


def main() -> None:
    warnings.filterwarnings("ignore", category=UserWarning)
    config.set_seed()
    splits = load_splits()
    tuning = pd.concat([splits["train"], splits["validation"]], ignore_index=True)
    results = {"rows_used": "training + validation seasons (the final model's fitting rows)",
               "logistic_regression": check_logistic(tuning),
               "decision_tree": check_tree(tuning, load_selected().features)}
    OUT.write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
