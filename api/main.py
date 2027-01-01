from fastapi import FastAPI
from pydantic import BaseModel
import pandas as pd
import joblib
from sqlalchemy.orm import Session
from api.db import engine, Prediction, Base
from fastapi.responses import FileResponse

app = FastAPI()
Base.metadata.create_all(engine)
model = joblib.load("models/glucose_model.joblib")
other_models = {minutes: joblib.load(f"models/glucose_model_{minutes}.joblib") for minutes in [30, 90, 120]}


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

@app.get("/")
def home():
    return FileResponse("api/static/index.html")

@app.post("/predict")
def predict(meal: Meal):
    row = pd.DataFrame([meal.model_dump()])
    change_60 = float(model.predict(row)[0])

    with Session(engine) as session:
        session.add(Prediction(**meal.model_dump(), change_60=change_60))
        session.commit()

    others = {f"change_{minutes}": float(m.predict(row)[0]) for minutes, m in other_models.items()}
    return {"change_60": change_60, **others}
