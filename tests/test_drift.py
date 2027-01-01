import numpy as np
import pandas as pd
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
