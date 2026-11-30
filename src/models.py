"""The models we compare: two baselines and five classical classifiers.

Every learned model is a scikit-learn Pipeline, so imputation and scaling are fitted
on training rows only. All use ``random_state=config.SEED``.

Class imbalance (about 1 unhealthy day in 4): models use ``class_weight="balanced"``
so missing an unhealthy day costs as much, in total, as the far more common clean
days. This shifts predicted probabilities upwards, so probabilities are calibrated
and the warning threshold is chosen on validation data later (M6), not taken as 0.5.
We do not oversample (e.g. SMOTE): synthetic days between real ones make no sense
for a time series.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

from src import config
from src.features import CALENDAR_FEATURES, EXOGENOUS_FEATURES, PM_FEATURES

MODEL_FEATURES = PM_FEATURES + EXOGENOUS_FEATURES
"""Inputs for the five-model comparison: the sensor's PM2.5 history plus CAMS and
weather drivers. Calendar features are left out. With one training season, month and
the Harmattan flag let a model learn "December = unhealthy"; on the Jun-Aug 2024 fold
that made full-feature models miss almost every unhealthy day (see the feature-set
comparison in notebooks/03_models.ipynb). Day of week has no signal (ROC-AUC 0.51)."""

FEATURE_SETS = {
    "PM2.5 history": PM_FEATURES,
    "PM2.5 + CAMS": PM_FEATURES + ["cams_pm25", "cams_dust", "cams_aod", "dust_change_1d"],
    "PM2.5 + all drivers": MODEL_FEATURES,
    "All + calendar": MODEL_FEATURES + [c for c in CALENDAR_FEATURES if c != "day_of_week"],
}
"""Feature sets compared across the validation season and the rolling folds."""

BASELINE_LR_FEATURES = PM_FEATURES
"""The logistic-regression baseline sees only the sensor's own PM2.5 history."""


def _imputer() -> SimpleImputer:
    # Median fill plus "was missing" flags, fitted on training rows only.
    return SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)


def logistic_regression(C: float = 1.0, class_weight: str | None = "balanced") -> Pipeline:
    return make_pipeline(
        _imputer(),
        StandardScaler(),
        LogisticRegression(C=C, class_weight=class_weight, max_iter=5000, random_state=config.SEED),
    )


def decision_tree(
    max_depth: int = 4, min_samples_leaf: int = 20, class_weight: str | None = "balanced"
) -> Pipeline:
    return make_pipeline(
        _imputer(),
        DecisionTreeClassifier(
            max_depth=max_depth,
            min_samples_leaf=min_samples_leaf,
            class_weight=class_weight,
            random_state=config.SEED,
        ),
    )


def random_forest(
    min_samples_leaf: int = 5,
    max_features: str | float = "sqrt",
    class_weight: str | None = "balanced_subsample",
    n_estimators: int = 500,
) -> Pipeline:
    return make_pipeline(
        _imputer(),
        RandomForestClassifier(
            n_estimators=n_estimators,
            min_samples_leaf=min_samples_leaf,
            max_features=max_features,
            class_weight=class_weight,
            n_jobs=-1,
            random_state=config.SEED,
        ),
    )


def gradient_boosting(
    learning_rate: float = 0.05,
    max_depth: int = 3,
    max_iter: int = 300,
    class_weight: str | None = "balanced",
) -> Pipeline:
    # Histogram gradient boosting handles missing values itself; no imputer needed.
    return make_pipeline(
        HistGradientBoostingClassifier(
            learning_rate=learning_rate,
            max_depth=max_depth,
            max_iter=max_iter,
            l2_regularization=1.0,
            class_weight=class_weight,
            early_stopping=False,
            random_state=config.SEED,
        )
    )


def svm(C: float = 1.0, gamma: str | float = "scale", class_weight: str | None = "balanced") -> Pipeline:
    return make_pipeline(
        _imputer(),
        StandardScaler(),
        SVC(
            C=C,
            gamma=gamma,
            kernel="rbf",
            class_weight=class_weight,
            probability=True,
            random_state=config.SEED,
        ),
    )


class RegressionScorer:
    """Predict tomorrow's PM2.5 with gradient boosting and use it as a warning score.

    Trained on the continuous target (log scale), so it learns from every day's value
    rather than only "above 35 or not". ``predict_proba`` returns a 0-1 score (a
    logistic squash around the threshold) for ranking metrics and thresholding; it is
    not a calibrated probability.
    """

    def __init__(self, threshold: float = config.PM25_THRESHOLD, scale: float = 0.25):
        self.threshold = threshold
        self.scale = scale
        self.model = HistGradientBoostingRegressor(
            learning_rate=0.05, max_depth=3, max_iter=300, l2_regularization=1.0,
            early_stopping=False, random_state=config.SEED,
        )

    def fit(self, X: pd.DataFrame, y_value: pd.Series) -> "RegressionScorer":
        self.model.fit(X, np.log1p(np.clip(y_value, 0, None)))  # PM2.5 is never negative
        return self

    def predicted_pm25(self, X: pd.DataFrame) -> np.ndarray:
        return np.expm1(self.model.predict(X))

    def predict_proba(self, X: pd.DataFrame) -> np.ndarray:
        gap = (np.log1p(self.predicted_pm25(X)) - np.log1p(self.threshold)) / self.scale
        p = 1 / (1 + np.exp(-gap))
        return np.column_stack([1 - p, p])


@dataclass(frozen=True)
class ModelSpec:
    name: str
    family: str  # "baseline", "classifier" or "regression"
    features: list[str]
    build: Callable[[], object]


def model_specs(features: list[str] | None = None) -> list[ModelSpec]:
    """Baseline LR, the five required classifiers, and the regression variant."""
    features = MODEL_FEATURES if features is None else features
    return [
        ModelSpec("Logistic regression (PM2.5 only)", "baseline", BASELINE_LR_FEATURES,
                  logistic_regression),
        ModelSpec("Logistic regression", "classifier", features, logistic_regression),
        ModelSpec("Decision tree", "classifier", features, decision_tree),
        ModelSpec("Random forest", "classifier", features, random_forest),
        ModelSpec("Gradient boosting", "classifier", features, gradient_boosting),
        ModelSpec("SVM (RBF)", "classifier", features, svm),
        ModelSpec("Gradient boosting regression", "regression", features, RegressionScorer),
    ]


def naive_rule_score(rows: pd.DataFrame) -> pd.Series:
    """'Tomorrow = today' as a score: today's PM2.5 so far. Warn when above 35."""
    return rows["pm25_today"]


def climatology_probability(train: pd.DataFrame, rows: pd.DataFrame) -> pd.Series:
    """Unhealthy share by calendar month in training data (overall share if a month is unseen)."""
    month_rate = train.groupby(train["date"].dt.month)["label"].mean()
    overall = float(train["label"].mean())
    return rows["date"].dt.month.map(month_rate).fillna(overall).astype(float)
