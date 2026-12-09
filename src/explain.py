"""Why the model said what it said: each input's push on one evening's forecast.

The final model is a linear pipeline (imputer, scaler, logistic regression), so its
log-odds for an evening is exactly ``intercept + sum(coef * scaled input)``. Each term
is that input's contribution. A positive term pushed the chance of a bad day up,
compared with an average training evening; a negative term pushed it down.

The imputer also adds "was missing" indicator columns. Their terms are folded into
the input they belong to, so there is one number per input and the sum still holds.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def contributions(pipeline, X: pd.DataFrame) -> tuple[pd.DataFrame, float] | None:
    """Per-input log-odds contributions for each row of ``X``, and the intercept.

    Returns None when the last step is not a linear model with ``coef_``
    (for example a random forest), because the split is then not exact.
    ``intercept + contributions.sum(axis=1)`` equals the model's log-odds.
    """
    last = pipeline[-1]
    if not hasattr(last, "coef_") or np.ravel(last.coef_).size == 0:
        return None
    Z = np.asarray(pipeline[:-1].transform(X), dtype=float)
    terms = Z * np.ravel(last.coef_)
    n = X.shape[1]
    out = terms[:, :n].copy()
    if terms.shape[1] > n:  # indicator columns from SimpleImputer(add_indicator=True)
        imputer = next((s for _, s in pipeline.steps if getattr(s, "indicator_", None) is not None), None)
        if imputer is None or terms.shape[1] - n != len(imputer.indicator_.features_):
            return None
        for j, col in enumerate(imputer.indicator_.features_):
            out[:, col] += terms[:, n + j]
    return pd.DataFrame(out, columns=list(X.columns), index=X.index), float(np.ravel(last.intercept_)[0])
