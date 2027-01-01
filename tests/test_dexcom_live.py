from datetime import datetime, timedelta
from types import SimpleNamespace
from ml.dexcom_live import current_and_trend

START = datetime(2027, 1, 1, 12, 0)


def reading(minutes, value):
    return SimpleNamespace(datetime=START + timedelta(minutes=minutes), value=value)


def test_current_and_trend():
    now, trend = current_and_trend([reading(30, 130), reading(25, 125), reading(0, 100)])
    assert now.value == 130
    assert trend == 30


def test_trend_unknown_without_old_reading():
    now, trend = current_and_trend([reading(30, 130), reading(25, 125)])
    assert trend is None
