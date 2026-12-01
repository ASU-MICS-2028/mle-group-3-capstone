"""Create the charts used by notebooks/01_eda.ipynb."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib.pyplot as plt

from src.eda import create_eda_figures, load_daily


def main() -> None:
    figures = create_eda_figures(load_daily())
    for _, figure in figures:
        plt.close(figure)
    print(f"Saved {len(figures)} EDA figures to reports/figures/")


if __name__ == "__main__":
    main()
