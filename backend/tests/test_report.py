"""PDF report test. Run from backend:  python -m pytest tests/test_report.py -q"""
import io
import os

import numpy as np
from PIL import Image

os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-123456")
os.environ["DATABASE_URL"] = "sqlite:///./data/test.db"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

c = TestClient(app)


def farmer(name):
    r = c.post("/api/auth/register",
               json={"name": name, "email": f"{name}{os.getpid()}@x.org", "password": "secret12"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_report_pdf():
    a, b = farmer("reporta"), farmer("reportb")
    buf = io.BytesIO()
    Image.fromarray((np.random.default_rng(3).random((64, 64, 3)) * 255).astype("uint8")).save(buf, "PNG")
    d = c.post("/api/diagnoses", files={"file": ("x.png", buf.getvalue(), "image/png")}, headers=a).json()
    while d["status"] == "asking":
        d = c.post(f"/api/diagnoses/{d['id']}/answer", json={"answer": "no"}, headers=a).json()

    r = c.get(f"/api/diagnoses/{d['id']}/report", headers=a)
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("application/pdf")
    assert r.content.startswith(b"%PDF")

    assert c.get(f"/api/diagnoses/{d['id']}/report", headers=b).status_code == 404