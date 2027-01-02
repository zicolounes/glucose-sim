import json
from types import SimpleNamespace
import joblib
import pandas as pd
import pytest
import ml.nightly as nightly
from ml.load import load_app_workouts, load_dexcom, load_meals


class FakeModel:
    # always predicts the average change it was trained on
    def __init__(self, target="change_60"):
        self.target = target

    def fit(self, table, drift):
        self.average = table[self.target].mean()
        self.meals = len(table)

    def predict(self, table):
        return pd.Series(self.average, index=table.index)


def test_saving_twice_makes_no_copies(tmp_path):
    readings = [SimpleNamespace(datetime=pd.Timestamp("2027-01-02 12:00", tz="America/New_York") + pd.Timedelta(minutes=5 * i), value=100 + i) for i in range(3)]
    assert nightly.save_readings(readings[:2], tmp_path / "saved.csv") == 2
    assert nightly.save_readings(readings, tmp_path / "saved.csv") == 3

    nightly.combine_glucose("tests/fake_dexcom.csv", tmp_path / "saved.csv", tmp_path / "all.csv")
    combined = load_dexcom(tmp_path / "all.csv")
    assert combined["Historic Glucose mg/dL"].tolist()[-3:] == [100, 101, 102]
    assert combined["time_utc"].iloc[-1] == pd.Timestamp("2027-01-02 17:10", tz="UTC")


def test_only_newer_foods_are_added(tmp_path):
    chat = {"eaten_at": ["2026-12-30T12:00:00-05:00", "2026-12-31T12:00:00.500000-05:00"], "meal": ["Old A", "Old B"], "carbs_g": 10, "protein_g": 1, "fat_g": 1, "notes": ["CHECK TIME", None]}
    pd.DataFrame({**chat, "message_time": chat["eaten_at"]}).to_csv(tmp_path / "chat.csv", index=False)
    pd.DataFrame({"eaten_at": ["2026-12-31 11:00:00-05:00", "2027-01-01 09:00:00-05:00"], "meal": ["Already there", "New"], "carbs_g": 20, "protein_g": 2, "fat_g": 2}).to_csv(tmp_path / "log.csv", index=False)
    nightly.combine_meals(tmp_path / "chat.csv", tmp_path / "log.csv", tmp_path / "all.csv")
    meals = load_meals(tmp_path / "all.csv")
    assert meals["meal"].tolist() == ["Old A", "Old B", "New"]
    assert meals["trusted"].tolist() == [False, True, True]
    assert meals["eaten_at"].iloc[2] == pd.Timestamp("2027-01-01 09:00", tz="America/New_York")


@pytest.mark.parametrize("old_guess, kept", [(0, True), (50, False)])
def test_new_model_must_win(tmp_path, monkeypatch, old_guess, kept):
    monkeypatch.setattr(nightly, "FoodGlucoseModel", FakeModel)
    times = pd.date_range("2027-01-01", periods=40, freq="6h", tz="UTC")
    # every meal really rises 50, except the early ones, so the new model guesses a bit under 50
    table = pd.DataFrame({"eaten_utc": times, **{f"change_{m}": [40.0] * 10 + [50.0] * 30 for m in nightly.MODEL_FILES}})
    for minutes, file in nightly.MODEL_FILES.items():
        old = FakeModel(f"change_{minutes}")
        old.average, old.meals = old_guess, 0
        joblib.dump(old, tmp_path / file)
    info = tmp_path / "info.json"

    info.write_text(json.dumps({"last_try": times[20].isoformat()}))
    assert "19 of 30" in nightly.try_new_models(table, table.rename(columns={"eaten_utc": "time_utc"}), tmp_path)[0]

    info.write_text(json.dumps({"last_try": times[5].isoformat()}))
    nightly.try_new_models(table, table.rename(columns={"eaten_utc": "time_utc"}), tmp_path)
    assert joblib.load(tmp_path / "glucose_model.joblib").meals == (40 if kept else 0)
    assert "0 of 30" in nightly.try_new_models(table, table.rename(columns={"eaten_utc": "time_utc"}), tmp_path)[0]      # no second try on the same meals


def test_the_same_workout_is_not_added_twice(tmp_path):
    (tmp_path / "typed.csv").write_text("start,end,type\n2026-03-01 16:00,2026-03-01 17:00,lifted\n")
    (tmp_path / "sheet.csv").write_text("start,end,type\n2026-03-01 16:25:00,2026-03-01 17:02:00,lifted\n2026-03-02 16:30:00,2026-03-02 17:45:00,lifted\n")
    nightly.combine_workouts(tmp_path / "typed.csv", tmp_path / "sheet.csv", tmp_path / "all.csv")
    workouts = load_app_workouts(tmp_path / "all.csv")
    assert workouts["end"].tolist() == [pd.Timestamp("2026-03-01 17:00", tz="America/New_York"), pd.Timestamp("2026-03-02 17:45", tz="America/New_York")]
    nightly.combine_workouts(tmp_path / "typed.csv", tmp_path / "missing.csv", tmp_path / "all.csv")
    assert len(load_app_workouts(tmp_path / "all.csv")) == 1
