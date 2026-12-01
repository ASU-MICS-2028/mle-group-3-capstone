"""Tests for the hand-written derivations (M8), on synthetic data."""

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier

from src.derivations import (
    best_split,
    gini,
    impurity_decrease,
    numerical_gradient,
    penalised_log_loss,
    penalised_log_loss_gradient,
    sigmoid,
)


def _data(seed=0, n=300, d=4):
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n, d))
    y = (X @ np.array([1.5, -1.0, 0.5, 0.0][:d]) + rng.normal(size=n) > 0.5).astype(float)
    return X, y


def test_sigmoid_is_stable_and_symmetric():
    z = np.array([-800.0, -2.0, 0.0, 2.0, 800.0])
    s = sigmoid(z)
    assert np.all(np.isfinite(s))
    assert s[2] == 0.5
    assert np.allclose(s + sigmoid(-z), 1.0)


def test_gradient_formula_matches_finite_differences():
    X, y = _data()
    rng = np.random.default_rng(1)
    w, b = rng.normal(size=X.shape[1]), 0.3
    analytic_w, analytic_b = penalised_log_loss_gradient(w, b, X, y, C=0.1)
    numeric_w, numeric_b = numerical_gradient(w, b, X, y, C=0.1)
    assert np.allclose(analytic_w, numeric_w, atol=1e-5)
    assert abs(analytic_b - numeric_b) < 1e-5


def test_gradient_is_zero_at_sklearns_solution():
    X, y = _data()
    fit = LogisticRegression(C=0.1, tol=1e-10, max_iter=10_000).fit(X, y)
    w, b = fit.coef_[0], fit.intercept_[0]
    grad_w, grad_b = penalised_log_loss_gradient(w, b, X, y, C=0.1)
    assert np.max(np.abs(grad_w)) < 1e-4 and abs(grad_b) < 1e-4
    # ...and moving away from it raises the objective.
    assert penalised_log_loss(w + 0.05, b, X, y, 0.1) > penalised_log_loss(w, b, X, y, 0.1)


def test_gini_values():
    assert gini(np.array([])) == 0.0
    assert gini(np.array([1, 1, 1])) == 0.0
    assert gini(np.array([0, 1, 0, 1])) == 0.5
    assert np.isclose(gini(np.array([0, 0, 0, 1])), 0.375)


def test_perfect_split_removes_all_impurity():
    y = np.array([0, 0, 1, 1])
    assert impurity_decrease(y, np.array([True, True, False, False])) == 0.5
    assert impurity_decrease(y, np.array([True, False, True, False])) == 0.0


def test_best_split_matches_sklearn_root():
    X, y = _data(seed=3)
    x = X[:, 0]
    tree = DecisionTreeClassifier(max_depth=1, min_samples_leaf=20, random_state=0)
    tree.fit(x.reshape(-1, 1), y)
    threshold, gain = best_split(x, y, min_samples_leaf=20)
    assert np.isclose(threshold, tree.tree_.threshold[0])
    sk_gain = tree.tree_.impurity[0] - sum(
        tree.tree_.n_node_samples[c] / len(y) * tree.tree_.impurity[c]
        for c in (tree.tree_.children_left[0], tree.tree_.children_right[0]))
    assert np.isclose(gain, sk_gain)
    assert np.isclose(gain, impurity_decrease(y, x <= threshold))
