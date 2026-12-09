"""src.explain: per-input contributions must add back up to the model's log-odds."""
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.explain import contributions


def _data(seed=0):
    rng = np.random.default_rng(seed)
    X = pd.DataFrame(rng.normal(size=(200, 3)), columns=["a", "b", "c"])
    X.loc[::7, "b"] = np.nan  # gives the imputer an indicator column to fold back
    y = (X["a"].fillna(0) + rng.normal(scale=0.5, size=200) > 0).astype(int)
    return X, y


def test_contributions_sum_to_log_odds():
    X, y = _data()
    pipe = make_pipeline(SimpleImputer(add_indicator=True), StandardScaler(), LogisticRegression()).fit(X, y)
    terms, intercept = contributions(pipe, X)
    assert list(terms.columns) == ["a", "b", "c"]
    p = pipe.predict_proba(X)[:, 1]
    np.testing.assert_allclose(intercept + terms.sum(axis=1), np.log(p / (1 - p)), atol=1e-9)


def test_strong_input_pushes_most():
    X, y = _data(1)
    pipe = make_pipeline(SimpleImputer(), StandardScaler(), LogisticRegression()).fit(X, y)
    terms, _ = contributions(pipe, X)
    assert terms.abs().mean().idxmax() == "a"


def test_non_linear_model_gives_none():
    X, y = _data()
    pipe = make_pipeline(SimpleImputer(), RandomForestClassifier(n_estimators=5, random_state=0)).fit(X, y)
    assert contributions(pipe, X) is None
