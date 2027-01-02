import os
import secrets
from datetime import datetime, timezone
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel
import pandas as pd
import joblib
from sqlalchemy.orm import Session
from api.db import engine, Prediction, Base
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from ml.dexcom_live import read_dexcom, current_and_trend

app = FastAPI()
app.mount("/static/fonts", StaticFiles(directory="api/static/fonts", check_dir=False))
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

# ---- my private page: same web page, but it needs SITE_PASSWORD and fills in my live glucose ----
security = HTTPBasic()

def signed_in(login: HTTPBasicCredentials = Depends(security)):
    # any username works, only the password is checked. No SITE_PASSWORD set = nobody gets in
    password = os.environ.get("SITE_PASSWORD", "")
    if not password or not secrets.compare_digest(login.password.encode(), password.encode()):
        raise HTTPException(401, "Wrong password", headers={"WWW-Authenticate": "Basic"})

@app.get("/me", dependencies=[Depends(signed_in)])
def my_page():
    return FileResponse("api/static/index.html")

@app.get("/me/glucose", dependencies=[Depends(signed_in)])
def my_glucose(response: Response):
    response.headers["Cache-Control"] = "no-store"  # never keep a copy of my readings
    try:
        readings = read_dexcom()
    except Exception as error:
        print("Dexcom error:", type(error).__name__)
        raise HTTPException(502, "Could not reach Dexcom")
    if not readings:
        raise HTTPException(503, "No Dexcom readings in the last hour")
    now, trend = current_and_trend(readings)
    minutes_ago = (datetime.now(timezone.utc) - now.datetime).total_seconds() / 60
    return {"glucose": now.value, "trend_30": trend, "minutes_ago": round(minutes_ago)}

@app.post("/me/predict", dependencies=[Depends(signed_in)])
def my_predict(meal: Meal):
    return run_prediction(meal, user_id=1)

@app.post("/predict")
def predict(meal: Meal):
    return run_prediction(meal, user_id=0)  # 0 = a visitor on the public demo

def run_prediction(meal, user_id):
    row = pd.DataFrame([meal.model_dump()])
    change_60 = float(model.predict(row)[0])

    with Session(engine) as session:
        session.add(Prediction(**meal.model_dump(), change_60=change_60, user_id=user_id))
        session.commit()

    others = {f"change_{minutes}": float(m.predict(row)[0]) for minutes, m in other_models.items()}
    return {"change_60": change_60, **others}
