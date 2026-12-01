"""Choose the threshold, refit the selected model, score the test season, save (M6)."""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src import config
from src.experiment import load_splits
from src.final import META_FILE, MODEL_FILE, run_final


def main() -> None:
    warnings.filterwarnings("ignore", category=UserWarning)
    config.set_seed()
    out = run_final(load_splits())
    print(json.dumps(out["threshold"], indent=2))
    overall = out["results"].loc[out["results"]["subset"] == "all"]
    print(overall[["method", "recall", "precision", "pr_auc", "bss_vs_persistence"]].round(3)
          .to_string(index=False))
    print(f"Saved {MODEL_FILE.relative_to(config.ROOT)} and {META_FILE.relative_to(config.ROOT)}; "
          "reports/results_final.csv and results_final_ci.csv")


if __name__ == "__main__":
    main()
