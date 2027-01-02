# Reads the Food Log tab of my Google Sheet, which my CALORIES chat fills in.
# The sheet's own small script (SHEET_URL) only answers if it gets my secret SHEET_KEY.
import os
import pandas as pd
import requests


def read_food_log():
    url, key = os.environ.get("SHEET_URL"), os.environ.get("SHEET_KEY")
    if not url or not key:
        return None      # not linked yet
    response = requests.post(url, json={"key": key}, timeout=20)
    response.raise_for_status()
    answer = response.json()
    if "rows" not in answer:
        raise ValueError("the sheet refused the key")
    return clean_food_log(answer["rows"])


def read_workouts():
    # the Workouts tab, which my gym tracker fills in. None if it isn't linked yet
    url, key = os.environ.get("SHEET_URL"), os.environ.get("SHEET_KEY")
    if not url or not key:
        return None
    response = requests.post(url, json={"key": key, "want": "workouts"}, timeout=20)
    response.raise_for_status()
    rows = response.json().get("workouts")
    return clean_workouts(rows) if rows else None


def clean_workouts(rows):
    # rows as the sheet shows them: Date, Start, End, Type, ID. Same columns as app_workouts.csv
    workouts = []
    for date, start, end, kind, _ in rows:
        start = pd.to_datetime(f"{date} {start}", format="%Y-%m-%d %I:%M %p", errors="coerce")
        end = pd.to_datetime(f"{date} {end}", format="%Y-%m-%d %I:%M %p", errors="coerce")
        if pd.isna(start) or pd.isna(end):      # the header or a blank row
            continue
        if end < start:      # finished after midnight
            end = end + pd.Timedelta(days=1)
        # under 5 minutes is a mistake, and over 4 hours means I forgot to tap Finish
        if pd.Timedelta(minutes=5) <= end - start <= pd.Timedelta(hours=4):
            workouts.append({"start": start, "end": end, "type": "lifted"})
    return pd.DataFrame(workouts, columns=["start", "end", "type"])


def clean_food_log(rows):
    # rows as the sheet shows them: Date, Calories, Protein, Carbs, Fat, Time, Food
    foods = []
    last_date, last_time = None, None
    for date, calories, protein, carbs, fat, time, food in rows:
        if food.startswith("Daily total"):      # before Dec 25, 2026 each day is one total, not a meal
            continue
        eaten = pd.to_datetime(f"{date} {time}", format="%Y-%m-%d %I:%M %p", errors="coerce")
        if pd.isna(eaten):      # the header, blank rows, or a time like "lunch"
            continue
        # a 1 AM food written after that day's evening foods really belongs to the next day
        if date == last_date and eaten.hour < 5 and last_time.hour >= 18:
            eaten = eaten + pd.Timedelta(days=1)
        else:
            last_date, last_time = date, eaten
        number = lambda text: float(text.replace(",", "") or 0)
        foods.append({"eaten_at": eaten, "meal": food, "carbs_g": number(carbs), "protein_g": number(protein), "fat_g": number(fat)})
    foods = pd.DataFrame(foods, columns=["eaten_at", "meal", "carbs_g", "protein_g", "fat_g"])
    foods["eaten_at"] = pd.to_datetime(foods["eaten_at"]).dt.tz_localize("America/New_York", ambiguous=True, nonexistent="shift_forward")
    return foods.sort_values("eaten_at", kind="stable").reset_index(drop=True)


def latest_meal(foods, now):
    # foods less than 30 minutes apart are one meal, same as in build_table
    foods = foods[foods["eaten_at"] <= now]
    if foods.empty:
        return None
    number = (foods["eaten_at"].diff() > pd.Timedelta(minutes=30)).cumsum()
    meal = foods[number == number.iloc[-1]]
    earlier = foods[number < number.iloc[-1]]
    start = meal["eaten_at"].iloc[0]
    since = 360 if earlier.empty else min(360, (start - earlier["eaten_at"].iloc[-1]).total_seconds() / 60)
    return {
        "started_at": start.isoformat(), "minutes_ago": round((now - start).total_seconds() / 60),
        "minutes_since_last_food": round((now - meal["eaten_at"].iloc[-1]).total_seconds() / 60),
        "food": ", ".join(meal["meal"]), "carbs_g": round(meal["carbs_g"].sum()), "protein_g": round(meal["protein_g"].sum()),
        "fat_g": round(meal["fat_g"].sum()), "mins_since_last_meal": round(since),
    }
