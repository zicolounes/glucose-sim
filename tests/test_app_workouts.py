from ml.load import load_app_workouts, build_table

def test_real_end_times():
    df = load_app_workouts("tests/fake_app_workouts.csv")
    minutes = (df["end"] - df["start"]).dt.total_seconds() / 60
    assert minutes.tolist() == [60, 90]

def test_build_table_uses_app_workouts():
    t = build_table("tests/fake_build_libre.csv", "tests/fake_build_meals_claude.csv", "tests/fake_build_meals_chatgpt.csv", "tests/fake_build_checkins.csv", "tests/fake_build_summer.csv", app_workouts_path="tests/fake_app_workouts.csv")
    assert t["mins_since_workout"].iloc[0] == 60
