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
