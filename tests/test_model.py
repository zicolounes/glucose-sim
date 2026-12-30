import pandas as pd
from ml.model import GlucoseModel


def test_model():
    fake = pd.DataFrame({
    "carbs_g":              [50, 80, 20, 100, 0],
    "protein_g":            [30, 20, 40, 25, 35],
    "fat_g":                [10, 15, 20, 5, 25],
    "trend_30":             [0, 5, -3, 2, 0],
    "workout_after":        [False, True, False, False, True],
    "mins_since_workout":   [360, 60, 360, 120, 30],
    "glucose_at_meal":      [95, 110, 85, 100, 120],
    "hour":                 [8, 13, 19, 12, 21],
    "mins_since_last_meal": [360, 240, 300, 180, 360],
    "change_60":            [30, 45, 10, 60, -5],
    })


    model = GlucoseModel()
    model.fit(fake)
    pred = model.predict(fake.head(2))
    assert len(pred) == 2
    assert pd.isna(pred).any() != True