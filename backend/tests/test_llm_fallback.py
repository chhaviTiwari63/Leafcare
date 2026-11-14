"""LLM safety tests. No real Groq calls: the language model is replaced by fakes.
Run from the backend folder:  python -m pytest tests/test_llm_fallback.py -q
"""
import io
import os

import numpy as np
from PIL import Image

os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-123456")
os.environ["DATABASE_URL"] = "sqlite:///./data/test.db"

from fastapi.testclient import TestClient  # noqa: E402

import app.main as main  # noqa: E402
from ml import agents, config, pipeline  # noqa: E402
from ml.detector import get_detector  # noqa: E402


def advice_state(disease="Tomato___Early_blight"):
    classes = list(get_detector().classes)
    p = np.full(len(classes), 0.001)
    p[classes.index(disease)] = 1.0
    return {"probs": (p / p.sum()).tolist(), "classes": classes, "questions": [], "road": "sure"}


def test_checker_removes_banned_pesticide(monkeypatch):
    def fake_llm(prompt, **kw):
        if "NOT supported" in prompt:
            return '{"unsupported": []}'
        return "Remove infected lower leaves. Spray endosulfan every week. Use mulch."
    monkeypatch.setattr(agents, "llm_available", lambda: True)
    monkeypatch.setattr(agents, "ask_llm", fake_llm)
    s = pipeline._give_advice(advice_state())
    assert "endosulfan" not in s["advice"].lower()
    assert "endosulfan" in s["check"]["banned"]
    assert "Remove infected lower leaves" in s["advice"]


def test_llm_failure_falls_back_to_document_text(monkeypatch):
    def broken_llm(prompt, **kw):
        raise RuntimeError("Still rate-limited after 15 tries")
    monkeypatch.setattr(agents, "llm_available", lambda: True)
    monkeypatch.setattr(agents, "ask_llm", broken_llm)
    s = pipeline._give_advice(advice_state())
    assert s["status"] == "answered"
    assert s["advice"].strip()
    assert s["advice"] == agents._management_section(s["context"][0]["source"])
    assert s["check"]["grounding_checked"] is False


def test_hindi_translation_shown_to_hindi_user(monkeypatch):
    monkeypatch.setattr(main, "llm_available", lambda: True)
    monkeypatch.setattr(main, "translate", lambda text, lang: "हिंदी में सलाह")
    c = TestClient(main.app)
    r = c.post("/api/auth/register", json={"name": "H", "email": f"h{os.getpid()}@x.org", "password": "secret12"})
    H = {"Authorization": f"Bearer {r.json()['token']}"}
    assert c.patch("/api/auth/me", json={"language": "hi"}, headers=H).json()["language"] == "hi"
    b = io.BytesIO()
    Image.fromarray((np.random.default_rng(7).random((64, 64, 3)) * 255).astype("uint8")).save(b, "PNG")
    d = c.post("/api/diagnoses", files={"file": ("x.png", b.getvalue(), "image/png")}, headers=H).json()
    while d["status"] == "asking":
        d = c.post(f"/api/diagnoses/{d['id']}/answer", json={"answer": "no"}, headers=H).json()
    assert c.get(f"/api/diagnoses/{d['id']}", headers=H).json()["advice"] == "हिंदी में सलाह"


def test_failed_translation_is_not_cached(monkeypatch):
    monkeypatch.setattr(main, "llm_available", lambda: True)
    monkeypatch.setattr(main, "translate", lambda text, lang: text)   # translation failed -> English back
    c = TestClient(main.app)
    r = c.post("/api/auth/register", json={"name": "F", "email": f"f{os.getpid()}@x.org", "password": "secret12",
                                           "language": "hi"})
    H = {"Authorization": f"Bearer {r.json()['token']}"}
    b = io.BytesIO()
    Image.fromarray((np.random.default_rng(8).random((64, 64, 3)) * 255).astype("uint8")).save(b, "PNG")
    d = c.post("/api/diagnoses", files={"file": ("y.png", b.getvalue(), "image/png")}, headers=H).json()
    monkeypatch.setattr(main, "translate", lambda text, lang: "अब हिंदी")  # Groq works again
    assert c.get(f"/api/diagnoses/{d['id']}", headers=H).json()["advice"] == "अब हिंदी"
