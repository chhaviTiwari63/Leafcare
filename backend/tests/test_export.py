"""Expert-label export test. Run from backend:  python -m pytest tests/test_export.py -q"""
import io
import os
import zipfile

import numpy as np
from PIL import Image

os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-123456")
os.environ["DATABASE_URL"] = "sqlite:///./data/test.db"

from fastapi.testclient import TestClient  # noqa: E402

from app.auth import hash_password  # noqa: E402
from app.db import Diagnosis, SessionLocal, User  # noqa: E402
from app.main import app  # noqa: E402

c = TestClient(app)
PID = os.getpid()


def login_as(role):
    email = f"{role}{PID}@x.org"
    db = SessionLocal()
    if not db.query(User).filter(User.email == email).first():
        db.add(User(name=role, email=email, password_hash=hash_password("secret12"), role=role))
        db.commit()
    db.close()
    r = c.post("/api/auth/login", json={"email": email, "password": "secret12"})
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_export_labels():
    r = c.post("/api/auth/register", json={"name": "F", "email": f"farmer{PID}@x.org", "password": "secret12"})
    farmer = {"Authorization": f"Bearer {r.json()['token']}"}
    buf = io.BytesIO()
    Image.fromarray((np.random.default_rng(5).random((64, 64, 3)) * 255).astype("uint8")).save(buf, "PNG")
    d = c.post("/api/diagnoses", files={"file": ("x.png", buf.getvalue(), "image/png")}, headers=farmer).json()

    db = SessionLocal()                       # put the case in the expert queue
    row = db.get(Diagnosis, d["id"])
    row.status = "abstained"
    db.commit()
    classes = row.state["classes"]
    db.close()

    expert, admin = login_as("expert"), login_as("admin")
    rep = c.post(f"/api/expert/{d['id']}/reply", json={"disease": classes[0], "reply": "Expert answer for test."},
                 headers=expert)
    assert rep.status_code == 200, rep.text

    r = c.get("/api/admin/export-labels", headers=admin)
    assert r.status_code == 200, r.text
    z = zipfile.ZipFile(io.BytesIO(r.content))
    names = z.namelist()
    assert "labels.csv" in names, names
    assert any(n.startswith(classes[0] + "/") and n.endswith(".jpg") for n in names), names
    assert str(d["id"]) in z.read("labels.csv").decode()

    assert c.get("/api/admin/export-labels", headers=farmer).status_code == 403
