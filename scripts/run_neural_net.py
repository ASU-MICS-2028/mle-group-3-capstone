"""Round 3: a small neural network against the current model (docs/experiment_protocol.md).

Same folds, rows, metrics and paired bootstrap as round 1. Tuning period only: the test
season is dropped before any of this code sees it. Writes
reports/experiments/round3_neural_net.csv and round3_paired_vs_current.csv.

    python scripts/run_neural_net.py
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from src import config  # noqa: E402
from src.experiment import load_modelling_table  # noqa: E402
from src.experiments import (  # noqa: E402
    adopted, current_model, headline, neural_net, out_of_fold, paired_vs_current, tuning_table,
)
from src.tuning import monthly_folds, reference_predictions, summarise  # noqa: E402

OUT = config.ROOT / "reports" / "experiments"
N_BOOT = 4000


def main() -> None:
    warnings.filterwarnings("ignore")
    config.set_seed()
    daily = pd.read_csv(config.DAILY_PM25_FILE)
    tuning = tuning_table(load_modelling_table(), daily)
    assert tuning["date"].max() < pd.Timestamp(config.TEST_START)
    folds = monthly_folds(tuning)
    current = out_of_fold(current_model(), tuning, folds)
    preds = {"Naive rule (tomorrow = today)": reference_predictions(tuning, folds),
             "Current final model": current}
    nets = {"N1 neural net, 16 units": neural_net((16,)),
            "N2 neural net, 32 + 16 units": neural_net((32, 16))}
    for name, run in nets.items():
        preds[name] = out_of_fold(run, tuning, folds)

    level = 1 - 0.05 / (3 * len(nets))
    paired, verdicts = [], {}
    for name in nets:
        p = paired_vs_current(current, preds[name], level=level, n_boot=N_BOOT)
        verdicts[name] = adopted(p)
        p95 = paired_vs_current(current, preds[name], level=0.95, n_boot=N_BOOT)
        p["ci95_low"], p["ci95_high"] = p95["ci_low"].to_numpy(), p95["ci_high"].to_numpy()
        paired.append(p.assign(challenger=name, level=level, adopted=verdicts[name]))
    paired = pd.concat(paired, ignore_index=True)

    table = pd.DataFrame([{"experiment": n, **summarise(p), **headline(p)} for n, p in preds.items()])
    table["adopted"] = table["experiment"].map(verdicts)
    table.round(4).to_csv(OUT / "round3_neural_net.csv", index=False)
    paired.round(4).to_csv(OUT / "round3_paired_vs_current.csv", index=False)

    show = ["experiment", "A_pr_auc", "B_bss_vs_persistence", "C_pr_auc_clean_today",
            "matched_precision", "onset_recall_at_matched", "adopted"]
    print(table[[c for c in show if c in table]].round(3).to_string(index=False))
    print(f"\nIntervals at {level:.2%} (K = {len(nets)}, 3 metrics, {N_BOOT} draws)")
    print(paired[["challenger", "metric", "difference", "ci_low", "ci_high", "ci95_low",
                  "ci95_high"]].round(3).to_string(index=False))
    print("\nAdopted:", [n for n, ok in verdicts.items() if ok] or "none")


if __name__ == "__main__":
    main()
