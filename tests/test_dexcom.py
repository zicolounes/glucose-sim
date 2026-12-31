from ml.load import load_dexcom, load_libre, build_table

def test_keeps_only_glucose_rows():
    df = load_dexcom("tests/fake_dexcom.csv")
    assert len(df) == 34
    assert (df["sensor"] == "dexcom").all()

def test_low_and_high_become_numbers():
    df = load_dexcom("tests/fake_dexcom.csv")
    assert df["Historic Glucose mg/dL"].tolist()[-2:] == [40, 400]

def test_time_is_utc():
    df = load_dexcom("tests/fake_dexcom.csv")
    assert str(df["time_utc"].dt.tz) == "UTC"
    assert df["time_utc"].iloc[0].hour == 19

def test_columns_match_libre():
    dexcom = load_dexcom("tests/fake_dexcom.csv")
    libre = load_libre("tests/fake_libre.csv")
    assert set(dexcom.columns) - {"sensor"} <= set(libre.columns)

def test_build_table_uses_libre_and_dexcom():
    t = build_table("tests/fake_build_libre.csv", "tests/fake_build_meals_dexcom.csv", "tests/fake_build_meals_chatgpt.csv", "tests/fake_build_checkins.csv", "tests/fake_build_summer.csv", "tests/fake_dexcom.csv")
    assert t["meal"].tolist() == ["test dinner"]
    assert t["change_60"].iloc[0] == 40
    assert t["peak_120"].iloc[0] == 400
