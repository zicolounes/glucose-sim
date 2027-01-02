from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
import api.main
from api.db import engine, Prediction
from tests.test_api import meal

client = TestClient(api.main.app)
login = ("me", "test-password")


@pytest.fixture(autouse=True)
def fake_settings(monkeypatch):
    # a made-up password and made-up readings, so tests never contact Dexcom
    now = datetime.now(timezone.utc)
    readings = [SimpleNamespace(datetime=now - timedelta(minutes=m), value=v) for m, v in [(2, 130), (32, 110)]]
    monkeypatch.setenv("SITE_PASSWORD", "test-password")
    monkeypatch.setattr(api.main, "read_dexcom", lambda: readings)


def last_user_id():
    with Session(engine) as session:
        return session.scalars(select(Prediction.user_id).order_by(Prediction.id.desc())).first()


@pytest.mark.parametrize("wrong", [None, ("me", "nope"), ("me", "")])
def test_private_pages_need_the_password(wrong):
    assert client.get("/me", auth=wrong).status_code == 401
    assert client.get("/me/glucose", auth=wrong).status_code == 401
    assert client.post("/me/predict", json=meal, auth=wrong).status_code == 401
    assert client.get("/me/meal", auth=wrong).status_code == 401
    assert client.post("/me/track", json=meal, auth=wrong).status_code == 401


def test_nobody_gets_in_without_a_site_password(monkeypatch):
    monkeypatch.delenv("SITE_PASSWORD")
    assert client.get("/me/glucose", auth=("me", "")).status_code == 401


def test_my_glucose():
    response = client.get("/me/glucose", auth=login)
    assert response.json() == {"glucose": 130, "trend_30": 20, "minutes_ago": 2}
    assert response.headers["cache-control"] == "no-store"


def test_dexcom_failure_gives_clear_error(monkeypatch):
    def fail():
        raise RuntimeError("secret details")
    monkeypatch.setattr(api.main, "read_dexcom", fail)
    response = client.get("/me/glucose", auth=login)
    assert response.status_code == 502
    assert "secret" not in response.text


def test_public_page_stays_open_and_is_saved_separately():
    assert client.get("/").status_code == 200
    assert client.post("/predict", json=meal).status_code == 200
    assert last_user_id() == 0
    assert client.post("/me/predict", json=meal, auth=login).status_code == 200
    assert last_user_id() == 1


def follow(monkeypatch, minutes_in, rise):
    # made-up readings every 5 minutes: flat at 110, then `rise` mg/dL per minute since the meal
    now = datetime.now(timezone.utc)
    readings = [SimpleNamespace(datetime=now - timedelta(minutes=m), value=110 + rise * max(0, minutes_in - m)) for m in range(0, 120, 5)]
    monkeypatch.setattr(api.main, "read_dexcom", lambda minutes=60: readings)
    started = (now - timedelta(minutes=minutes_in)).isoformat()
    return client.post("/me/track", json={**meal, "started_at": started}, auth=login)


def test_following_a_meal_uses_my_real_readings(monkeypatch):
    flat, rising = follow(monkeypatch, 40, 0).json(), follow(monkeypatch, 40, 2).json()
    assert [p["minute"] for p in rising["predictions"]] == [60, 90, 120]      # 30 has already passed
    assert rising["minutes_in"] == 40 and rising["readings"][-1]["glucose"] == 190
    assert rising["predictions"][0]["glucose"] > flat["predictions"][0]["glucose"] + 40


def test_following_needs_a_recent_meal(monkeypatch):
    assert follow(monkeypatch, 130, 0).status_code == 422
    assert follow(monkeypatch, -30, 0).status_code == 422


def test_sheet_problem_gives_clear_error(monkeypatch):
    def fail():
        raise RuntimeError("secret details")
    monkeypatch.setattr(api.main, "read_food_log", lambda: None)
    assert client.get("/me/meal", auth=login).json() is None      # not linked yet
    monkeypatch.setattr(api.main, "read_food_log", fail)
    response = client.get("/me/meal", auth=login)
    assert response.status_code == 502 and "secret" not in response.text
