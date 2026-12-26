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
    workouts.loc[workouts["start"].isin(soccer_times), "type"] = "soccer"
    return workouts[["start", "end", "endestimated", "type"]]

def load_meals(path):
    m = pd.read_csv(path)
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

