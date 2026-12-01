"""The two derivations in the report's Methods section, written out as code (M8).

1. Logistic regression: the sigmoid, the L2-penalised log-loss scikit-learn minimises,
   and its gradient. At scikit-learn's fitted weights the gradient should be ~0.
2. Decision tree: Gini impurity and the impurity decrease of a split. An exhaustive
   search over one feature's thresholds should pick the same split scikit-learn picks.

These are written for clarity, not speed; the models themselves are fitted with
scikit-learn. ``scripts/check_derivations.py`` runs both checks on our real data.
"""

from __future__ import annotations

import numpy as np


# --- 1. Logistic regression -------------------------------------------------------

def sigmoid(z: np.ndarray) -> np.ndarray:
    """sigma(z) = 1 / (1 + e^-z), computed without overflow for large |z|."""
    z = np.asarray(z, dtype=float)
    out = np.empty_like(z)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def penalised_log_loss(w: np.ndarray, b: float, X: np.ndarray, y: np.ndarray, C: float) -> float:
    """scikit-learn's objective: J(w, b) = 1/2 ||w||^2 + C * sum_i loss_i.

    loss_i = -[y_i log p_i + (1 - y_i) log(1 - p_i)], p_i = sigma(w.x_i + b).
    Written as log(1 + e^z) - y z, which is the same quantity but stable.
    The intercept b is not penalised.
    """
    z = X @ w + b
    per_row = np.logaddexp(0.0, z) - y * z
    return 0.5 * float(w @ w) + C * float(per_row.sum())


def penalised_log_loss_gradient(
    w: np.ndarray, b: float, X: np.ndarray, y: np.ndarray, C: float
) -> tuple[np.ndarray, float]:
    """dJ/dw = w + C * X^T (p - y),  dJ/db = C * sum_i (p_i - y_i)."""
    residual = sigmoid(X @ w + b) - y
    return w + C * (X.T @ residual), C * float(residual.sum())


def numerical_gradient(
    w: np.ndarray, b: float, X: np.ndarray, y: np.ndarray, C: float, eps: float = 1e-6
) -> tuple[np.ndarray, float]:
    """Central finite differences of ``penalised_log_loss``: checks the formula above."""
    grad_w = np.zeros_like(w, dtype=float)
    for j in range(len(w)):
        step = np.zeros_like(w, dtype=float)
        step[j] = eps
        grad_w[j] = (penalised_log_loss(w + step, b, X, y, C)
                     - penalised_log_loss(w - step, b, X, y, C)) / (2 * eps)
    grad_b = (penalised_log_loss(w, b + eps, X, y, C)
              - penalised_log_loss(w, b - eps, X, y, C)) / (2 * eps)
    return grad_w, grad_b


# --- 2. Decision tree splits -------------------------------------------------------

def gini(y: np.ndarray) -> float:
    """G = 1 - sum_k p_k^2. For two classes, G = 2 p (1 - p). Empty node -> 0."""
    y = np.asarray(y)
    if y.size == 0:
        return 0.0
    p = y.mean()
    return float(2 * p * (1 - p))


def impurity_decrease(y: np.ndarray, go_left: np.ndarray) -> float:
    """Delta G = G(parent) - (n_L/n) G(left) - (n_R/n) G(right)."""
    y = np.asarray(y)
    go_left = np.asarray(go_left, dtype=bool)
    n, n_left = y.size, int(go_left.sum())
    return gini(y) - n_left / n * gini(y[go_left]) - (n - n_left) / n * gini(y[~go_left])


def best_split(x: np.ndarray, y: np.ndarray, min_samples_leaf: int = 1) -> tuple[float, float]:
    """Try every threshold on one feature; return (threshold, impurity decrease).

    Candidate thresholds are midpoints between consecutive distinct values, as in
    scikit-learn. A row goes left when x <= threshold. Splits leaving fewer than
    ``min_samples_leaf`` rows on either side are skipped.

    Uses running class counts, so all thresholds cost one pass after sorting.
    """
    order = np.argsort(x, kind="mergesort")
    xs, ys = np.asarray(x, float)[order], np.asarray(y, float)[order]
    n = ys.size
    parent = gini(ys)
    left_pos = np.cumsum(ys)[:-1]          # positives among the first k rows, k = 1..n-1
    n_left = np.arange(1, n)
    n_right = n - n_left
    right_pos = ys.sum() - left_pos
    p_l, p_r = left_pos / n_left, right_pos / n_right
    child = n_left / n * 2 * p_l * (1 - p_l) + n_right / n * 2 * p_r * (1 - p_r)
    valid = (xs[1:] > xs[:-1]) & (n_left >= min_samples_leaf) & (n_right >= min_samples_leaf)
    if not valid.any():
        return float("nan"), 0.0
    gain = np.where(valid, parent - child, -np.inf)
    k = int(np.argmax(gain))
    return float((xs[k] + xs[k + 1]) / 2), float(gain[k])
