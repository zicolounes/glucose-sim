import joblib
import numpy as np
import pandas as pd
import pytest
from ml.load import build_drift_table
from ml.model import DriftGlucoseModel


def test_drift_table_changes():
    drift = build_drift_table("tests/fake_build_libre.csv", "tests/fake_dexcom.csv")
    noon = drift[drift["time_utc"] == pd.Timestamp("2026-12-10 17:00", tz="UTC")]
    assert noon["glucose_at_meal"].iloc[0] == 100
    assert noon["hour"].iloc[0] == 12
    assert noon["trend_30"].iloc[0] == 0
    assert noon["change_60"].iloc[0] == 50


def test_drift_model_predicts():
    rng = np.random.default_rng(0)
    n = 2000
    drift = pd.DataFrame({
        "time_utc": pd.date_range("2026-01-01", periods=n, freq="5min", tz="UTC"),
        "glucose_at_meal": rng.uniform(70, 200, n),
        "trend_30": rng.uniform(-30, 30, n),
        "hour": rng.integers(0, 24, n),
    })
    drift["change_60"] = 110 - drift["glucose_at_meal"]      # always goes back to 110
    meals = drift.iloc[::50].copy()
    meals["eaten_utc"] = meals["time_utc"]
    meals["carbs_g"] = rng.uniform(0, 100, len(meals))
    for col in ["protein_g", "fat_g", "mins_since_workout", "mins_since_last_meal"]:
        meals[col] = 10
    meals["workout_after"] = False
    meals["change_60"] = meals["change_60"] + meals["carbs_g"]

    model = DriftGlucoseModel()
    model.fit(meals, drift)
    test = meals.head(2).copy()
    test["glucose_at_meal"] = 110
    test["carbs_g"] = [0, 100]
    low_carbs, high_carbs = model.predict(test)
    assert high_carbs > low_carbs


@pytest.mark.parametrize("file", ["glucose_model", "glucose_model_30", "glucose_model_90", "glucose_model_120"])
def test_saved_models_make_sense_about_food(file):
    model = joblib.load(f"models/{file}.joblib")
    meals = pd.DataFrame({"carbs_g": [0, 10, 50, 100, 200, 1000]})
    for name, value in {"protein_g": 0, "fat_g": 0, "trend_30": 0, "workout_after": False, "mins_since_workout": 360, "glucose_at_meal": 100, "hour": 12, "mins_since_last_meal": 360}.items():
        meals[name] = value
    changes = model.predict(meals)
    assert changes[0] == model.drift_model.predict(meals[model.drift_features])[0]   # no food = no food effect
    assert (np.diff(changes) >= 0).all()                                             # more carbs never means less glucose
