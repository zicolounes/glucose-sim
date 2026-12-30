from fastapi import FastAPI
from pydantic import BaseModel
import pandas as pd
import joblib


app = FastAPI()
model = joblib.load("models/glucose_model.joblib")


class Meal(BaseModel):
    carbs_g: float
    protein_g: float
    fat_g: float
    trend_30: float
    workout_after: bool
    mins_since_workout: float
    glucose_at_meal: float
    hour: int
    mins_since_last_meal: float

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/predict")
def predict(meal: Meal):
    row = pd.DataFrame([meal.model_dump()])
    pred = model.predict(row)
    return {"change_60": float(pred[0])}
