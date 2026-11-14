"""Real-model test: runs the full research pipeline on the photos in tests/sample_leaves/.

Run from the backend folder (with .venv active):
    python -m pytest tests/test_real_inference.py -s -q

It is SKIPPED automatically when the trained models or router.json are missing.
"""
import os
import time
from pathlib import Path

import pytest

from ml import config, pipeline
from ml.detector import get_detector
from ml.rag import readable

SAMPLES = Path(__file__).parent / "sample_leaves"
NEEDED = [os.path.join(config.MODELS_DIR, f"{m}.pt") for m in config.MODELS] + [config.ROUTER_FILE]
MISSING = [os.path.basename(p) for p in NEEDED if not os.path.exists(p)]


@pytest.mark.skipif(bool(MISSING), reason=f"trained files missing in backend/outputs: {MISSING}")
def test_real_models_on_sample_leaves(tmp_path):
    det = get_detector()
    assert not det.demo, "Detector is still in demo mode"

    photos = sorted(p for p in SAMPLES.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    assert photos, f"Put some leaf photos in {SAMPLES}"

    get_detector()                       # models loaded once; timing below is per photo
    rows = []
    for p in photos:
        t0 = time.perf_counter()
        state = pipeline.start(str(p), str(tmp_path / f"{p.stem}_cam.png"))
        seconds = time.perf_counter() - t0
        top = max(range(len(state["probs"])), key=lambda i: state["probs"][i])
        rows.append({
            "photo": p.name,
            "road": state["road"],
            "status": state["status"],
            "top_guess": readable(state["classes"][top]),
            "confidence": round(state["probs"][top], 3),
            "models": ", ".join(readable(c) for c in state["per_model"].values()),
            "question": (state.get("pending") or {}).get("question", ""),
            "heatmap": (tmp_path / f"{p.stem}_cam.png").exists(),
            "seconds": round(seconds, 2),
        })

    print("\n\nphoto | road | status | top guess | confidence | 3 model votes | heat map | seconds")
    for r in rows:
        print(f"{r['photo']} | {r['road']} | {r['status']} | {r['top_guess']} | {r['confidence']} | "
              f"{r['models']} | {r['heatmap']} | {r['seconds']}")
        if r["question"]:
            print(f"    first question: {r['question']}")

    for r in rows:
        assert r["road"] in ("sure", "unsure", "unknown")
        assert r["seconds"] < 10, f"{r['photo']} took {r['seconds']} s (aim for under 3 s on CPU)"
