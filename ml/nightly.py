# Runs once a day on my computer: saves new Dexcom readings and meals, then checks if newer models are better.
# Everything it writes goes in data/auto (private, never on GitHub). The live site and models/ are never touched.
# Run by hand with: python -m ml.nightly
import json
import os
import shutil
from pathlib import Path
import joblib
import pandas as pd
from dotenv import load_dotenv
from ml.dexcom_live import read_dexcom
from ml.food_sheet import read_food_log, read_workouts
from ml.load import build_table, build_drift_table
from ml.model import FoodGlucoseModel

AUTO = Path("data/auto")
NEW_MEALS = 30      # wait for this many new meals before trying new models
TEST_MEALS = 15     # the newest of them are the test, which neither model has seen
MODEL_FILES = {30: "glucose_model_30.joblib", 60: "glucose_model.joblib", 90: "glucose_model_90.joblib", 120: "glucose_model_120.joblib"}


def save_readings(readings, path):
    # adds new readings to my saved ones. Dexcom only reaches back 24 hours, so this has to run daily
    new = pd.DataFrame({"time_utc": [pd.Timestamp(r.datetime).tz_convert("UTC").floor("s") for r in readings], "glucose": [r.value for r in readings]})
    if path.exists():
        old = pd.read_csv(path)
        old["time_utc"] = pd.to_datetime(old["time_utc"], utc=True)
        new = pd.concat([old, new], ignore_index=True)
    new = new.drop_duplicates("time_utc").sort_values("time_utc")
    new.to_csv(path, index=False)
    return len(new)


def combine_glucose(clarity_path, saved_path, out_path):
    # my Clarity export, then my saved readings, in the format load_dexcom already reads
    time, glucose = "Timestamp (YYYY-MM-DDThh:mm:ss)", "Glucose Value (mg/dL)"
    clarity = pd.read_csv(clarity_path)
    clarity = clarity.loc[clarity["Event Type"] == "EGV", [time, "Event Type", glucose]]
    saved = pd.read_csv(saved_path)
    local = pd.to_datetime(saved["time_utc"], utc=True).dt.tz_convert("America/New_York").dt.tz_localize(None)
    # when clocks go back, 1-2 AM happens twice and can't be told apart, so skip that hour
    clear = local.dt.tz_localize("America/New_York", ambiguous="NaT").notna()
    saved = pd.DataFrame({time: local.dt.strftime("%Y-%m-%dT%H:%M:%S"), "Event Type": "EGV", glucose: saved["glucose"]})
    saved = saved[clear & (local > pd.to_datetime(clarity[time]).max())]
    pd.concat([clarity, saved], ignore_index=True).to_csv(out_path, index=False)


def combine_meals(chat_path, food_log_path, out_path):
    # meals from my old chat export, then newer foods from my sheet, in the format load_meals already reads
    chat = pd.read_csv(chat_path, dtype={"notes": str})
    for column in ["eaten_at", "message_time"]:
        chat[column] = pd.to_datetime(chat[column], utc=True, format="ISO8601")
    foods = pd.read_csv(food_log_path)
    foods["eaten_at"] = pd.to_datetime(foods["eaten_at"], utc=True)
    foods["message_time"] = foods["eaten_at"]
    foods = foods[foods["eaten_at"] > chat["eaten_at"].max()]
    meals = pd.concat([chat, foods], ignore_index=True)
    for column in ["eaten_at", "message_time"]:
        meals[column] = meals[column].dt.strftime("%Y-%m-%dT%H:%M:%S.%f+00:00")
    meals.to_csv(out_path, index=False)


def combine_workouts(typed_path, sheet_path, out_path):
    # workouts I typed in before, plus the ones from my gym tracker that don't overlap them (those are the same workout)
    typed = pd.read_csv(typed_path)
    if sheet_path.exists():
        sheet = pd.read_csv(sheet_path)
        starts, ends = pd.to_datetime(typed["start"]), pd.to_datetime(typed["end"])
        new = [not ((starts < pd.Timestamp(w.end)) & (ends > pd.Timestamp(w.start))).any() for w in sheet.itertuples()]
        typed = pd.concat([typed, sheet[new]], ignore_index=True)
    for column in ["start", "end"]:
        typed[column] = pd.to_datetime(typed[column], format="mixed").dt.strftime("%Y-%m-%d %H:%M")
    typed.to_csv(out_path, index=False)


def try_new_models(table, drift, folder):
    # a fair contest on my newest meals: the model in use against one that also learned from newer meals
    info_path = folder / "info.json"
    last_try = pd.Timestamp(json.loads(info_path.read_text())["last_try"])
    table = table.dropna(subset=[f"change_{m}" for m in MODEL_FILES]).sort_values("eaten_utc")
    waiting = (table["eaten_utc"] > last_try).sum()
    if waiting < NEW_MEALS:
        return [f"{waiting} of {NEW_MEALS} new meals, no training yet"]

    test = table.iloc[-TEST_MEALS:]
    first = test["eaten_utc"].iloc[0]
    results = []
    for minutes, file in MODEL_FILES.items():
        target = f"change_{minutes}"
        gap = pd.Timedelta(minutes=minutes + 10)      # a training answer must be known before the test starts
        candidate = FoodGlucoseModel(target)
        candidate.fit(table[table["eaten_utc"] + gap < first], drift[drift["time_utc"] + gap < first])
        old_miss = (joblib.load(folder / file).predict(test) - test[target]).abs().mean()
        new_miss = (candidate.predict(test) - test[target]).abs().mean()
        kept = new_miss < old_miss
        if kept:
            final = FoodGlucoseModel(target)      # it won, so now it may learn from every meal
            final.fit(table, drift)
            joblib.dump(final, folder / "new.joblib", compress=3)
            os.replace(folder / "new.joblib", folder / file)
        results.append(f"{minutes} min: old miss {old_miss:.1f}, new miss {new_miss:.1f}, " + ("switched to new" if kept else "kept old"))
    # the next contest needs 30 newer meals, so it can't win just by trying the same test again
    info_path.write_text(json.dumps({"last_try": test["eaten_utc"].iloc[-1].isoformat()}))
    return results


def setup(folder):
    # the first night starts from copies of the models in models/
    folder.mkdir(parents=True, exist_ok=True)
    if not (folder / "info.json").exists():
        for file in [*MODEL_FILES.values(), "live_drift.joblib"]:
            shutil.copy(Path("models") / file, folder / file)
        trained_until = pd.to_datetime(pd.read_csv("data/raw/meals_claude.csv")["eaten_at"], utc=True, format="ISO8601").max()
        (folder / "info.json").write_text(json.dumps({"last_try": trained_until.isoformat()}))


def main():
    load_dotenv()
    models = AUTO / "models"
    setup(models)
    notes = []

    # each step has its own try: if the sheet is down, my glucose still gets saved
    try:
        notes.append(f"{save_readings(read_dexcom(1440), AUTO / 'dexcom_saved.csv')} readings saved")
    except Exception as error:
        notes.append(f"Dexcom failed ({type(error).__name__})")
    try:
        foods = read_food_log()
        if foods is None:
            notes.append("sheet not linked")
        else:
            foods.to_csv(AUTO / "food_log.csv", index=False)
            notes.append(f"{len(foods)} foods in sheet")
    except Exception as error:
        notes.append(f"sheet failed ({type(error).__name__})")
    try:
        workouts = read_workouts()
        if workouts is None:
            notes.append("no Workouts tab yet")
        else:
            workouts.to_csv(AUTO / "workouts.csv", index=False)
            notes.append(f"{len(workouts)} workouts in sheet")
    except Exception as error:
        notes.append(f"workouts failed ({type(error).__name__})")
    try:
        combine_glucose("data/raw/dexcom.csv", AUTO / "dexcom_saved.csv", AUTO / "dexcom_all.csv")
        combine_meals("data/raw/meals_claude.csv", AUTO / "food_log.csv", AUTO / "meals_all.csv")
        combine_workouts("data/raw/app_workouts.csv", AUTO / "workouts.csv", AUTO / "workouts_all.csv")
        table = build_table("data/glucosedata1229.csv", AUTO / "meals_all.csv", "data/raw/meals_chatgpt.csv", "data/raw/gym_checkins.csv", "data/raw/gym_days_chatgpt.csv", AUTO / "dexcom_all.csv", AUTO / "workouts_all.csv")
        drift = build_drift_table("data/glucosedata1229.csv", AUTO / "dexcom_all.csv")
        notes += [f"{len(table)} usable meals"] + try_new_models(table, drift, models)
    except Exception as error:
        notes.append(f"training failed ({type(error).__name__})")

    line = f"{pd.Timestamp.now():%Y-%m-%d %H:%M} | " + " | ".join(notes)
    with open(AUTO / "log.txt", "a", encoding="utf-8") as log:
        log.write(line + "\n")
    print(line)


if __name__ == "__main__":
    main()
