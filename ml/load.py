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
