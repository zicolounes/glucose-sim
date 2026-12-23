from ml.load import load_libre

def test_drops_scans_and_duplicates():
    df = load_libre("tests/fake_libre.csv")
    assert len(df) == 3

def test_time_is_utc():
    df = load_libre("tests/fake_libre.csv")
    assert str(df["time_utc"].dt.tz) == "UTC"

def test_artifact_flags_lows():
    df = load_libre("tests/fake_libre.csv")

    assert df["artifact"].sum() == 1
    masked = df[df["artifact"] == True]
    assert masked["Historic Glucose mg/dL"].tolist() == [50]
    
    
