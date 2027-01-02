import pytest
from fastapi.testclient import TestClient
from api.main import app
client = TestClient(app)
meal = {
    "carbs_g": 50, "protein_g": 20, "fat_g": 10, "trend_30": 0,
    "workout_after": False, "mins_since_workout": 360,
    "glucose_at_meal": 100, "hour": 12, "mins_since_last_meal": 360,
}

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

def test_predict():
    response = client.post("/predict", json=meal)
    assert response.status_code == 200
    assert "change_60" in response.json()

def test_predict_bad_input():
    bad = {**meal, "carbs_g": "lots"}
    response = client.post("/predict", json=bad)
    assert response.status_code == 422

def test_predict_has_all_chart_times():
    response = client.post("/predict", json=meal)
    for minutes in [30, 60, 90, 120]:
        assert isinstance(response.json()[f"change_{minutes}"], float)

@pytest.mark.parametrize("name, value", [
    ("carbs_g", -1), ("protein_g", -1), ("fat_g", -1), ("mins_since_workout", -1), ("mins_since_last_meal", -1),
    ("glucose_at_meal", 0), ("hour", -1), ("hour", 24),
])
def test_predict_rejects_impossible_numbers(name, value):
    assert client.post("/predict", json={**meal, name: value}).status_code == 422

def test_predict_allows_falling_glucose():
    assert client.post("/predict", json={**meal, "trend_30": -20}).status_code == 200
