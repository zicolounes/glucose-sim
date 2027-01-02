import json
import re
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)
page = Path("api/static/index.html").read_text(encoding="utf-8")
example = json.loads(re.search(r'id="example">(.*?)</script>', page, re.S).group(1))


def test_example_still_matches_the_model():
    # if this fails after retraining, copy the new numbers into the example in index.html
    result = client.post("/predict", json=example["meal"]).json()
    for name, change in example["result"].items():
        assert result[name] == pytest.approx(change, abs=0.1)


def test_example_matches_the_numbers_in_the_form():
    for name, value in example["meal"].items():
        if name != "workout_after":
            assert f'name="{name}" type="number" value="{value}"' in page


def test_safety_message_is_on_the_page():
    assert "Awareness tool only. Not for insulin dosing or medical decisions." in client.get("/").text
