import joblib
from ml.load import build_table, build_drift_table
from ml.model import FoodGlucoseModel, LiveDriftModel

table = build_table("data/glucosedata1229.csv", "data/raw/meals_claude.csv", "data/raw/meals_chatgpt.csv", "data/raw/gym_checkins.csv", "data/raw/gym_days_chatgpt.csv", "data/raw/dexcom.csv", "data/raw/app_workouts.csv")
drift = build_drift_table("data/glucosedata1229.csv", "data/raw/dexcom.csv")          
gm = FoodGlucoseModel()
gm.fit(table, drift)
joblib.dump(gm, "models/glucose_model.joblib", compress=3)

# one more model for each of the other times on the web app's chart
for minutes in [30, 90, 120]:
    target = f"change_{minutes}"
    other = FoodGlucoseModel(target)
    other.fit(table.dropna(subset=[target]), drift)
    joblib.dump(other, f"models/glucose_model_{minutes}.joblib", compress=3)

# follows my glucose curve while I eat (the live tracker on /me)
live = LiveDriftModel()
live.fit(drift)
joblib.dump(live, "models/live_drift.joblib", compress=3)

print("trained on", len(table), "meals and", len(drift), "glucose readings")