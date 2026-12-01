"""The prediction contract the app depends on."""
from datetime import date

import pandas as pd

from src import config
from src.predict import predict_next_day

D = date(2026, 12, 1)


def days(*values, start="2026-11-29"):
    """One site's daily table, one value per consecutive day."""
    return pd.DataFrame({
        "date": pd.date_range(start, periods=len(values), freq="D").strftime("%Y-%m-%d"),
        "pm25_mean": values,
    })


def test_above_threshold_gives_warning():
    f = predict_next_day(days(20.0, 30.0, 36.0), as_of=D, site="A")
    assert f.status == "warning"
    assert f.latest_pm25 == 36.0
    assert f.site == "A"


def test_below_threshold_gives_safe():
    assert predict_next_day(days(50.0, 50.0, 34.0), as_of=D).status == "safe"


def test_exactly_at_threshold_is_safe():
    """The label is 'above' the threshold, so equal counts as safe."""
    f = predict_next_day(days(1.0, 1.0, config.PM25_THRESHOLD), as_of=D)
    assert f.status == "safe"


def test_predicts_the_next_day():
    f = predict_next_day(days(10.0, 10.0, 10.0), as_of=D)
    assert (f.for_date - f.as_of).days == config.HORIZON_DAYS


def test_missing_reading_today_gives_no_data():
    f = predict_next_day(days(40.0, 40.0, None), as_of=D)
    assert f.status == "no_data"
    assert f.latest_pm25 is None


def test_no_row_for_today_gives_no_data():
    f = predict_next_day(days(40.0, 40.0), as_of=D)  # rows stop the day before
    assert f.status == "no_data"


def test_future_rows_are_ignored():
    """A reading from after the prediction evening must not change the answer."""
    with_future = days(10.0, 10.0, 10.0, 90.0)  # the 90 is 2 Dec, the day we predict
    assert predict_next_day(with_future, as_of=D).status == "safe"


# --- The trained-model path (issue P6), using a stand-in model -----------------
import numpy as np  # noqa: E402

from src.predict import TrainedModel, load_model  # noqa: E402


class FakePipeline:
    """Stands in for a fitted scikit-learn Pipeline: chance = today's PM2.5 / 100."""

    def predict_proba(self, X):
        p = np.clip(X["pm25_today"].to_numpy(dtype=float) / 100, 0, 1)
        return np.column_stack([1 - p, p])


def fake_model(seen=None, threshold=0.4):
    def make_features(rows):
        if seen is not None:
            seen.append(rows["date"].max())
        return pd.DataFrame({"date": rows["date"], "pm25_today": rows["pm25_mean"]})
    return TrainedModel(FakePipeline(), threshold, ["pm25_today"], "Stand-in", make_features)


def test_model_gives_a_probability_and_warning():
    f = predict_next_day(days(10.0, 10.0, 45.0), as_of=D, model=fake_model())
    assert f.status == "warning"
    assert f.probability == 0.45
    assert "Stand-in" in f.method


def test_model_below_its_threshold_is_safe():
    f = predict_next_day(days(10.0, 10.0, 30.0), as_of=D, model=fake_model(threshold=0.4))
    assert f.status == "safe" and f.probability == 0.30


def test_model_never_sees_future_rows():
    seen = []
    predict_next_day(days(10.0, 10.0, 10.0, 90.0), as_of=D, model=fake_model(seen))
    assert seen == ["2026-12-01"]


def test_model_with_missing_reading_today_gives_no_data():
    f = predict_next_day(days(40.0, 40.0, None), as_of=D, model=fake_model())
    assert f.status == "no_data" and f.probability is None


def test_no_saved_model_means_the_rule_is_used(tmp_path, monkeypatch):
    monkeypatch.setattr("src.predict.MODEL_FILE", tmp_path / "missing.joblib")
    assert load_model() is None


# --- Decision time: "today" means readings before 18:00 (P6) --------------------

def with_cutoff(full_day, to_cutoff):
    """days() plus the decision-time column the real daily table has."""
    table = days(*full_day)
    table["pm25_to_cutoff"] = to_cutoff
    return table


def test_rule_uses_readings_before_the_cutoff_not_the_full_day():
    # Full-day mean 50 includes the evening; at 18:00 only 20 is known.
    f = predict_next_day(with_cutoff([10.0, 10.0, 50.0], [10.0, 10.0, 20.0]), as_of=D)
    assert f.status == "safe" and f.latest_pm25 == 20.0


def test_no_reading_before_the_cutoff_gives_no_data():
    f = predict_next_day(with_cutoff([10.0, 10.0, 50.0], [10.0, 10.0, None]), as_of=D)
    assert f.status == "no_data"


def test_saved_model_runs_end_to_end(tmp_path, monkeypatch):
    """A real Pipeline saved the way src/final.py saves it, loaded the way the app loads it."""
    import json

    import joblib
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    from src.features import PM_FEATURES, make_features

    rng = np.random.default_rng(0)
    n = 90
    full = 20 + 25 * (np.sin(np.arange(n) / 9) > 0.3) + rng.normal(0, 3, n)
    daily = pd.DataFrame({
        "site": "5.651_-0.186",
        "date": pd.date_range(end="2026-12-01", periods=n, freq="D").strftime("%Y-%m-%d"),
        "pm25_mean": full,
        "pm25_to_cutoff": full - 2,
        "pm25_last6h": full - 1,
        "pm25_peak_hour": full + 8,
    })
    feats = make_features(daily)
    label = (pd.Series(full).shift(-1) > config.PM25_THRESHOLD).astype(int)
    keep = label.index[:-1]
    pipe = make_pipeline(SimpleImputer(), StandardScaler(), LogisticRegression(C=0.1))
    pipe.fit(feats.loc[keep, PM_FEATURES], label.loc[keep])

    joblib.dump(pipe, tmp_path / "final_model.joblib")
    (tmp_path / "final_model.json").write_text(json.dumps(
        {"name": "Logistic regression", "threshold": 0.5, "features": PM_FEATURES,
         "trained_on": "synthetic"}))
    monkeypatch.setattr("src.predict.MODEL_FILE", tmp_path / "final_model.joblib")
    monkeypatch.setattr("src.predict.MODEL_META", tmp_path / "final_model.json")
    monkeypatch.setattr("src.predict.DRIVERS_FILE", tmp_path / "no_drivers.csv")

    model = load_model()
    f = predict_next_day(daily, as_of=D, site="5.651_-0.186", model=model)
    assert f.status in {"warning", "safe"}
    assert 0.0 <= f.probability <= 1.0
    assert f.latest_pm25 == daily["pm25_to_cutoff"].iloc[-1]
    # The decision-time inputs reached the model (they were dropped before P6).
    row = model.make_features(daily).iloc[-1]
    assert row["pm25_last6h"] == daily["pm25_last6h"].iloc[-1]
