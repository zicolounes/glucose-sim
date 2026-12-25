from ml.load import load_meals

def test_drops_scans_and_duplicates():
    df = load_meals("tests/fake_meals.csv")
    assert df["trusted"].sum() == 2
    


    
