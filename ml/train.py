import joblib
from ml.load import build_table
from ml.model import GlucoseModel

table = build_table("data/glucosedata1229.csv", "data/raw/meals_claude.csv", "data/raw/meals_chatgpt.csv", "data/raw/gym_checkins.csv", "data/raw/gym_days_chatgpt.csv")          
gm = GlucoseModel()
gm.fit(table)
joblib.dump(gm, "models/glucose_model.joblib")
print("trained on", len(table), "meals")