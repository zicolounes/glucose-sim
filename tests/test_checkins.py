from ml.load import load_workouts

def test_removes_doubles():
    df = load_workouts("tests/fake_checkins.csv")
    assert len(df) == 2

