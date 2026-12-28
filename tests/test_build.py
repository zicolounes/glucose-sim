from ml.load import build_table

def test_change_60_winter():
    t = build_table("tests/fake_build_libre.csv", "tests/fake_build_meals_claude.csv", "tests/fake_build_meals_chatgpt.csv", "tests/fake_build_checkins.csv", "tests/fake_build_summer.csv")
    row = t[t["meal"] == "test lunch"]
    assert row["change_60"].iloc[0] == 50

def test_change_60_summer_meal_dropped():
    t = build_table("tests/fake_build_libre.csv", "tests/fake_build_meals_claude.csv", "tests/fake_build_meals_chatgpt.csv", "tests/fake_build_checkins.csv", "tests/fake_build_summer.csv")
    assert len(t) == 1