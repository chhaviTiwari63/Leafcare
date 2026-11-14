"""Run from the backend folder:  python -m pytest -q"""
import io
import os

import numpy as np
import pytest
from PIL import Image

os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-123456")
os.environ["DATABASE_URL"] = "sqlite:///./data/test.db"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

c = TestClient(app)


def photo(seed):
    b = io.BytesIO()
    Image.fromarray((np.random.default_rng(seed).random((64, 64, 3)) * 255).astype("uint8")).save(b, "PNG")
    return b.getvalue()


@pytest.fixture(scope="module")
def farmer():
    r = c.post("/api/auth/register", json={"name": "T", "email": f"t{os.getpid()}@x.org", "password": "secret12"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_health():
    assert c.get("/api/health").json()["ok"]


def test_rejects_non_image(farmer):
    assert c.post("/api/diagnoses", files={"file": ("a.txt", b"hi", "text/plain")}, headers=farmer).status_code == 400


def test_full_flow_reaches_a_final_state(farmer):
    roads = set()
    for i in range(30):
        d = c.post("/api/diagnoses", files={"file": (f"{i}.png", photo(i), "image/png")}, headers=farmer).json()
        steps = 0
        while d["status"] == "asking":
            assert d["question"]["text"]
            d = c.post(f"/api/diagnoses/{d['id']}/answer", json={"answer": "yes"}, headers=farmer).json()
            steps += 1
            assert steps <= 3
        assert d["status"] in ("answered", "abstained")
        roads.add(d["road"])
    if c.get("/api/health").json()["demo_mode"]:
        # demo mode spreads fake predictions over the roads
        assert {"sure", "unknown"} <= roads
    else:
        # real models: random-noise "photos" are not leaves, so they should NOT be answered as sure
        assert "sure" not in roads


def test_farmer_cannot_open_expert_queue(farmer):
    assert c.get("/api/expert/queue", headers=farmer).status_code == 403