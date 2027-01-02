import os
import secrets
from datetime import datetime, timezone
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import AwareDatetime, BaseModel, Field
import pandas as pd
import joblib
from sqlalchemy.orm import Session
from api.db import engine, Prediction, Base
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from ml.dexcom_live import read_dexcom, current_and_trend
from ml.food_sheet import read_food_log, latest_meal

app = FastAPI()
app.mount("/static/fonts", StaticFiles(directory="api/static/fonts", check_dir=False))
Base.metadata.create_all(engine)
# the live site uses models/. On my computer I can point this at data/auto/models, the self-trained ones
model_folder = os.environ.get("MODEL_FOLDER", "models")
model = joblib.load(f"{model_folder}/glucose_model.joblib")
other_models = {minutes: joblib.load(f"{model_folder}/glucose_model_{minutes}.joblib") for minutes in [30, 90, 120]}
live_model = joblib.load(f"{model_folder}/live_drift.joblib")


class Meal(BaseModel):
    carbs_g: float = Field(ge=0)   # ge = greater than or equal to, le = less than or equal to
    protein_g: float = Field(ge=0)
    fat_g: float = Field(ge=0)
    trend_30: float                # can be negative: that means glucose is falling
    workout_after: bool
    mins_since_workout: float = Field(ge=0)
    glucose_at_meal: float = Field(ge=39, le=401)   # what a Dexcom can report (39 = low, 401 = high)
    hour: int = Field(ge=0, le=23)
    mins_since_last_meal: float = Field(ge=0)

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

@app.get("/me/meal", dependencies=[Depends(signed_in)])
def my_last_meal(response: Response):
    # the newest meal in my Food Log sheet, or null if the sheet isn't linked
    response.headers["Cache-Control"] = "no-store"
    try:
        foods = read_food_log()
    except Exception as error:
        print("Sheet error:", type(error).__name__)
        raise HTTPException(502, "Could not read your Food Log sheet")
    return None if foods is None else latest_meal(foods, pd.Timestamp.now("America/New_York"))

class TrackedMeal(Meal):
    started_at: AwareDatetime

@app.post("/me/track", dependencies=[Depends(signed_in)])
def track_meal(meal: TrackedMeal, response: Response):
    # like a GPS: the first guess comes from the meal, then my real glucose takes over as time passes
    response.headers["Cache-Control"] = "no-store"
    start, now = pd.Timestamp(meal.started_at).tz_convert("UTC"), pd.Timestamp.now("UTC")
    minutes_in = (now - start).total_seconds() / 60
    if not -5 <= minutes_in <= 120:      # a few minutes of slack, in case my phone's clock is ahead
        raise HTTPException(422, "The meal must have started in the last 2 hours")
    try:
        readings = read_dexcom(180)
    except Exception as error:
        print("Dexcom error:", type(error).__name__)
        raise HTTPException(502, "Could not reach Dexcom")
    readings = pd.DataFrame([{"time_utc": pd.Timestamp(r.datetime).tz_convert("UTC"), "glucose_at_meal": float(r.value)} for r in readings], columns=["time_utc", "glucose_at_meal"])
    readings = readings.sort_values("time_utc")
    readings["minute"] = [(t - start).total_seconds() / 60 for t in readings["time_utc"]]
    near_start = readings[readings["minute"].abs() <= 10]
    if near_start.empty or (now - readings["time_utc"].iloc[-1]) > pd.Timedelta(minutes=15):
        raise HTTPException(503, "Dexcom has no readings for this meal")

    # first guess: the normal model, as if asked when I started eating
    first = near_start.loc[near_start["minute"].abs().idxmin()]
    at_start = live_model.curve(readings, pd.DatetimeIndex([first["time_utc"]])).iloc[0]
    row = pd.DataFrame([meal.model_dump(exclude={"started_at"})])
    row["glucose_at_meal"] = first["glucose_at_meal"]
    row["trend_30"] = 0 if pd.isna(at_start["d30"]) else at_start["d30"]
    row["hour"] = start.tz_convert("America/New_York").hour

    # then mix in my glucose curve: 30 minutes into a 60-minute guess means half and half
    last = readings.iloc[-1]
    passed = max(0, last["minute"])
    curve = live_model.curve(readings, pd.DatetimeIndex([last["time_utc"]]))
    predictions = []
    for minutes, m in sorted({**other_models, 60: model}.items()):
        if minutes > passed:
            from_meal = first["glucose_at_meal"] + float(m.predict(row)[0])
            from_curve = last["glucose_at_meal"] + live_model.predict(curve, minutes - passed)
            trust = passed / minutes
            predictions.append({"minute": minutes, "glucose": (1 - trust) * from_meal + trust * from_curve})
    real = readings[readings["minute"] >= first["minute"]]
    return {"minutes_in": round(passed), "readings": [{"minute": max(0, round(r.minute)), "glucose": r.glucose_at_meal} for r in real.itertuples()], "predictions": predictions}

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
