import pandas as pd

def load_libre(path):
    df = pd.read_csv(path, skiprows=1)
    historic = df[df["Record Type"] == 0].copy()
    historic["Device Timestamp"] = pd.to_datetime(historic["Device Timestamp"], format = "%m-%d-%Y %I:%M %p")
    historic = historic.sort_values("Device Timestamp")
    historic = historic[historic["Serial Number"] != "F50C8740-CA22-48AF-82CC-301DFD3F1822"]
    historic = historic[(historic["Device Timestamp"] < "2026-11-1 1:00") | (historic["Device Timestamp"] >= "2026-11-1 2:00") ].copy()
    historic["artifact"] = False
    historic.loc[(historic["Device Timestamp"] >= "2026-05-21 00:01") & (historic["Device Timestamp"] < "2026-05-21 09:27"), "artifact"] = True
    historic.loc[(historic["Device Timestamp"] >= "2026-06-18 15:04") & (historic["Device Timestamp"] < "2026-06-18 21:10"), "artifact"] = True
    historic.loc[(historic["Device Timestamp"] >= "2026-07-07 22:50") & (historic["Device Timestamp"] < "2026-07-07 23:40"), "artifact"] = True
    historic.loc[(historic["Device Timestamp"] >= "2026-08-08 21:02") & (historic["Device Timestamp"] < "2026-08-08 22:03"), "artifact"] = True
    historic["time_utc"] = historic["Device Timestamp"].dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    in_spain = (historic["Device Timestamp"] >= "2026-08-15 11:38") & (historic["Device Timestamp"] < "2026-08-22")
    historic.loc[in_spain, "time_utc"] = historic.loc[in_spain, "Device Timestamp"].dt.tz_localize("Europe/Madrid").dt.tz_convert("UTC")

    return historic

def load_dexcom(path):
    df = pd.read_csv(path)
    egv = df[df["Event Type"] == "EGV"].copy()
    # same column names as load_libre, so the two can be stacked with concat
    egv = egv.rename(columns={"Timestamp (YYYY-MM-DDThh:mm:ss)": "Device Timestamp", "Glucose Value (mg/dL)": "Historic Glucose mg/dL"})
    egv["Device Timestamp"] = pd.to_datetime(egv["Device Timestamp"])
    # Dexcom writes the words Low / High outside its 40-400 range
    egv["Historic Glucose mg/dL"] = pd.to_numeric(egv["Historic Glucose mg/dL"].replace({"Low": 40, "High": 400}))
    egv = egv.sort_values("Device Timestamp")
    egv["artifact"] = False
    egv["time_utc"] = egv["Device Timestamp"].dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    egv["sensor"] = "dexcom"
    return egv[["Device Timestamp", "Historic Glucose mg/dL", "artifact", "time_utc", "sensor"]]

def load_workouts(path):
    checkins = pd.read_csv(path)
    checkins["checked_in_at"] = pd.to_datetime(checkins["checked_in_at"]) 
    checkins["checked_in_at"]= checkins["checked_in_at"].dt.tz_localize("America/New_York")
    checkins = checkins.sort_values("checked_in_at")
    checkins = checkins[(checkins["access_granted"] == "Yes")]
    soccer_times = pd.to_datetime(["2026-09-17 21:17", "2026-09-24 21:28", "2026-10-01 21:27", "2026-10-08 21:01", "2026-10-11 20:57"]).tz_localize("America/New_York")
    is_soccer = checkins["checked_in_at"].isin(soccer_times)
    repeat = (checkins["checked_in_at"].diff() < pd.Timedelta(minutes = 180)) &( ~is_soccer)
    workouts = checkins[~repeat].copy()
    workouts["start"] = workouts["checked_in_at"]
    workouts["end"] = workouts["start"] + pd.Timedelta(minutes = 60)
    workouts["endestimated"] = True
    workouts["type"] = "lifted"
    workouts.loc[(workouts["start"] == pd.Timestamp("2026-12-04 22:41", tz="America/New_York")), "type"] = "basketball"
    fake = workouts["start"] == pd.Timestamp("2026-10-23 17:41", tz="America/New_York")
    workouts = workouts[~fake]
    bench_test = workouts["start"] == pd.Timestamp("2026-12-19 13:34", tz="America/New_York")   # quick bench max test, not a full lift
    workouts = workouts[~bench_test]
    workouts.loc[workouts["start"].isin(soccer_times), "type"] = "soccer"
    return workouts[["start", "end", "endestimated", "type"]]

def load_app_workouts(path):
    workouts = pd.read_csv(path)
    workouts["start"] = pd.to_datetime(workouts["start"]).dt.tz_localize("America/New_York")
    workouts["end"] = pd.to_datetime(workouts["end"]).dt.tz_localize("America/New_York")
    workouts["endestimated"] = False   # real end times from the app, not start + 60
    workouts = workouts.sort_values("start")
    return workouts[["start", "end", "endestimated", "type"]]

def load_meals(path):
    m = pd.read_csv(path, dtype={"notes":str})
    m["eaten_at"] = pd.to_datetime(m["eaten_at"], utc = True)
    m["eaten_at"] = m["eaten_at"].dt.tz_convert("America/New_York")
    m = m.sort_values("eaten_at")
    m["message_time"] = pd.to_datetime(m["message_time"], utc = True)
    m["message_time"] = m["message_time"].dt.tz_convert("America/New_York")
    m["trusted"] = ~m["notes"].str.startswith("CHECK TIME", na=False)
    m["trusted"] = m["trusted"] & ~m["notes"].str.contains("DAY LOOKS INCOMPLETE", na=False)
    start = pd.Timestamp("2026-12-14 18:00", tz="America/New_York")
    end = pd.Timestamp("2026-12-17 00:00", tz="America/New_York")
    m.loc[(m["message_time"] > start) & (m["message_time"] < end), "trusted" ] = False
    return m[["eaten_at" , "meal", "carbs_g", "protein_g", "fat_g", "trusted"]]

def build_table(libre_path, claude_meals_path,  gpt_meals_path, checkins_path, summer_path, dexcom_path=None, app_workouts_path=None):
    
   
    

    glucose = load_libre(libre_path)
    glucose["sensor"] = "libre"
    if dexcom_path is not None:
        dexcom = load_dexcom(dexcom_path)
        dexcom = dexcom[dexcom["time_utc"] > glucose["time_utc"].max()]   # Libre wins if both sensors overlap
        glucose = pd.concat([glucose, dexcom], ignore_index=True)
    meals = load_meals(claude_meals_path)
    mealsgpt = load_meals(gpt_meals_path)

    meals = pd.concat([meals, mealsgpt], ignore_index = True)
    workouts = load_workouts(checkins_path)

    summer = pd.read_csv(summer_path)
    summer = summer[summer["workout_start"].notna()]          # keep rows with a time
    summer["start"] = pd.to_datetime(summer["workout_start"], utc=True)
    summer["end"] = summer["start"] + pd.Timedelta(minutes=60)
    summer["type"] = summer["label"]

    ny_date = summer["start"].dt.tz_convert("America/New_York").dt.date.astype(str)
    summer = summer[~ny_date.isin(["2026-08-26", "2026-09-12"])]   # already in gym scans

    workouts["start"] = workouts["start"].dt.tz_convert("UTC")
    workouts["end"] = workouts["end"].dt.tz_convert("UTC")
    workouts = pd.concat([workouts, summer[["start", "end", "type"]]], ignore_index=True)
    if app_workouts_path is not None:
        app_workouts = load_app_workouts(app_workouts_path)
        app_workouts["start"] = app_workouts["start"].dt.tz_convert("UTC")
        app_workouts["end"] = app_workouts["end"].dt.tz_convert("UTC")
        workouts = pd.concat([workouts, app_workouts], ignore_index=True)
    workouts = workouts.sort_values("end")
    meals = meals[meals["trusted"]].copy()
    glucose = glucose[~glucose["artifact"]]

    meals["eaten_utc"] = meals["eaten_at"].dt.tz_convert("UTC")

    meals = meals.sort_values("eaten_utc")
    glucose = glucose.sort_values("time_utc")


    new = meals["eaten_utc"].diff() > pd.Timedelta(minutes=30)
    new.iloc[0] = True

    meals["event"] = new.cumsum()

    meals = meals.groupby("event").agg(
        eaten_at=("eaten_at", "first"),
        eaten_utc=("eaten_utc", "first"),
        meal=("meal", " + ".join),
        carbs_g=("carbs_g", "sum"),
        protein_g=("protein_g", "sum"),
        fat_g=("fat_g", "sum"),
    ).reset_index()

    table = pd.merge_asof(meals, glucose[["time_utc", "Historic Glucose mg/dL"]], left_on="eaten_utc", right_on="time_utc", direction="nearest", tolerance=pd.Timedelta(minutes=10))

    table = table.rename(columns={"Historic Glucose mg/dL": "glucose_at_meal"})
    

    table["tm30"] = table["eaten_utc"] - pd.Timedelta(minutes=30)
    gm30 = glucose[["time_utc", "Historic Glucose mg/dL"]].rename(columns={"time_utc": "time_m30", "Historic Glucose mg/dL": "glucose_m30"})
    table = pd.merge_asof(table, gm30[["time_m30", "glucose_m30"]], left_on="tm30", right_on="time_m30", direction="nearest", tolerance=pd.Timedelta(minutes=10))
    table["trend_30"] = table["glucose_at_meal"] - table["glucose_m30"]



    def add_glucose_at(table, glucose, minutes):
        table[f"t{minutes}"] = table["eaten_utc"] + pd.Timedelta(minutes=minutes)
        g = glucose[["time_utc", "Historic Glucose mg/dL"]].rename(columns={"time_utc": f"time_{minutes}", "Historic Glucose mg/dL": f"glucose_{minutes}"})
        table = pd.merge_asof(table, g, left_on=f"t{minutes}", right_on=f"time_{minutes}",direction="nearest", tolerance=pd.Timedelta(minutes=10))
        table[f"change_{minutes}"] = table[f"glucose_{minutes}"] - table["glucose_at_meal"]
        return table


    for m in [30, 60, 90, 120]:
        table = add_glucose_at(table, glucose, m)

    
    
    def peak_after(row):
        window = glucose[(glucose["time_utc"] >= row["eaten_utc"]) & (glucose["time_utc"] <= row["eaten_utc"] + pd.Timedelta(minutes=120))]
        return window["Historic Glucose mg/dL"].max()


    table["peak_120"] = table.apply(peak_after, axis=1)
    table["rise_120"] = table["peak_120"] - table["glucose_at_meal"]


    table["carbs_to_protein"] = (table["carbs_g"]) / (table["protein_g"] + 1)
    table["carbs_to_fat"] = (table["carbs_g"]) / (table["fat_g"] + 1)




    def workout_after(row):
        mask = (workouts["start"] >= row["eaten_utc"]) & (workouts["start"] <= row["eaten_utc"] + pd.Timedelta(minutes=60))
        return mask.any()

    table["workout_after"] = table.apply(workout_after, axis=1)


    w = workouts[["end"]].sort_values("end")
    w["end"] = w["end"].dt.tz_convert("UTC")
    table = pd.merge_asof(table, w, left_on="eaten_utc", right_on="end", direction="backward")
    table["mins_since_workout"] = (table["eaten_utc"] - table["end"]).dt.total_seconds() / 60

    table["mins_since_workout"] = table["mins_since_workout"].clip(upper=360)
    table["hour"] = table["eaten_at"].dt.hour
    table["mins_since_last_meal"] = (table["eaten_utc"].diff().dt.total_seconds()/60).clip(upper=360).fillna(360)
    
    
    table = table.dropna(subset=["glucose_at_meal", "change_60"])


    table = table.loc[table["carbs_g"] != 0]

    
   
        
    table["mins_since_workout"] = table["mins_since_workout"].fillna(360)
    table = table.dropna(subset=["trend_30"])
    return table

def build_drift_table(libre_path, dexcom_path):
    # one row per glucose reading (no meals needed), with the same column names the model uses
    glucose = pd.concat([load_libre(libre_path), load_dexcom(dexcom_path)], ignore_index=True)
    glucose = glucose[~glucose["artifact"]].sort_values("time_utc")
    drift = glucose[["time_utc", "Historic Glucose mg/dL"]].rename(columns={"Historic Glucose mg/dL": "glucose_at_meal"})
    drift["hour"] = drift["time_utc"].dt.tz_convert("America/New_York").dt.hour

    for name, minutes in [("before_30", -30), ("after_30", 30), ("after_60", 60), ("after_90", 90), ("after_120", 120)]:
        g = glucose[["time_utc", "Historic Glucose mg/dL"]].rename(columns={"time_utc": f"time_{name}", "Historic Glucose mg/dL": name})
        drift["t"] = drift["time_utc"] + pd.Timedelta(minutes=minutes)
        drift = pd.merge_asof(drift, g, left_on="t", right_on=f"time_{name}", direction="nearest", tolerance=pd.Timedelta(minutes=10))

    drift["trend_30"] = drift["glucose_at_meal"] - drift["before_30"]
    for minutes in [30, 60, 90, 120]:
        drift[f"change_{minutes}"] = drift[f"after_{minutes}"] - drift["glucose_at_meal"]
    return drift[["time_utc", "glucose_at_meal", "trend_30", "hour", "change_30", "change_60", "change_90", "change_120"]]
