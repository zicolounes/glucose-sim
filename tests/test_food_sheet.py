from types import SimpleNamespace
import pandas as pd
import pytest
import ml.food_sheet as food_sheet

# made-up foods, laid out like my Food Log tab
ROWS = [
    ["Date", "Calories", "Protein (g)", "Carbs (g)", "Fat (g)", "Time", "Food"],
    ["2026-03-01", "2,000", "100", "200", "70", "", "Daily total (before itemized logging)"],
    ["2026-03-01", "2,000", "100", "200", "70", "9:00 PM", "Daily total (before itemized logging)"],
    ["2026-03-02", "90", "1", "20", "0", "lunch", "No real time"],
    ["2026-03-02", "1,200", "10", "40", "2", "12:00 PM", "Bread"],
    ["2026-03-02", "100", "8", "12", "5", "12:20 PM", "Milk"],
    ["2026-03-02", "300", "5", "30", "9", "11:00 PM", "Pizza"],
    ["2026-03-02", "50", "", "10", "0", "1:30 AM", "Candy"],
    ["", "", "", "", "", "", ""],
]


def test_food_log_is_cleaned():
    foods = food_sheet.clean_food_log(ROWS)
    assert list(foods["meal"]) == ["Bread", "Milk", "Pizza", "Candy"]
    assert foods["protein_g"].iloc[3] == 0
    assert foods["eaten_at"].iloc[3] == pd.Timestamp("2026-03-03 01:30", tz="America/New_York")      # after midnight


def test_latest_meal_joins_foods_eaten_together():
    foods = food_sheet.clean_food_log(ROWS)
    meal = food_sheet.latest_meal(foods, pd.Timestamp("2026-03-02 12:45", tz="America/New_York"))
    assert (meal["food"], meal["carbs_g"], meal["minutes_ago"], meal["mins_since_last_meal"]) == ("Bread, Milk", 52, 45, 360)
    meal = food_sheet.latest_meal(foods, pd.Timestamp("2026-03-02 23:10", tz="America/New_York"))
    assert (meal["food"], meal["mins_since_last_meal"]) == ("Pizza", 360)
    assert food_sheet.latest_meal(foods, pd.Timestamp("2026-03-01", tz="America/New_York")) is None


def test_sheet_needs_settings_and_the_right_key(monkeypatch):
    monkeypatch.delenv("SHEET_URL", raising=False)
    assert food_sheet.read_food_log() is None
    monkeypatch.setenv("SHEET_URL", "https://example.test")
    monkeypatch.setenv("SHEET_KEY", "made-up")
    refused = SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"error": "wrong key"})
    monkeypatch.setattr(food_sheet.requests, "post", lambda *a, **k: refused)
    with pytest.raises(ValueError):
        food_sheet.read_food_log()


def test_workouts_are_cleaned():
    workouts = food_sheet.clean_workouts([
        ["Date", "Start", "End", "Type", "ID"],
        ["2026-03-02", "4:30 PM", "5:45 PM", "Push", "a"],
        ["2026-03-02", "11:30 PM", "12:40 AM", "Pull", "b"],      # ends after midnight
        ["2026-03-03", "1:00 PM", "9:00 PM", "Legs", "c"],        # forgot to tap Finish
        ["2026-03-04", "1:00 PM", "1:01 PM", "Oops", "d"],
    ])
    assert list(workouts["end"]) == [pd.Timestamp("2026-03-02 17:45"), pd.Timestamp("2026-03-03 00:40")]


def test_old_sheet_script_counts_as_no_workouts(monkeypatch):
    # before I update the script, it answers every question with the food log
    monkeypatch.setenv("SHEET_URL", "https://example.test")
    monkeypatch.setenv("SHEET_KEY", "made-up")
    old = SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"rows": ROWS})
    monkeypatch.setattr(food_sheet.requests, "post", lambda *a, **k: old)
    assert food_sheet.read_workouts() is None
