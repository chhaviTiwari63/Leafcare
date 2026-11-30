"""LeafCare API: the research pipeline as a web service.

Run (from the backend folder):  uvicorn app.main:app --reload
API docs:                       http://localhost:8000/docs
"""
import io
import os
import uuid

from dotenv import load_dotenv

# Load backend/.env (GROQ_API_KEY, SECRET_KEY, ...) before anything reads the environment.
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))
from collections import Counter
from datetime import datetime, timedelta, timezone

import numpy as np
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ml import config as ml_config
from ml import pipeline
from ml.agents import reload_knowledge
from ml.detector import get_detector
from ml.llm import LANGUAGES, llm_available, translate
from ml.rag import readable

from .auth import create_token, current_user, hash_password, require_role, verify_password
from .db import Diagnosis, User, get_db, init_db
from .settings import BASE_DIR, CORS_ORIGINS, MAX_UPLOAD_MB, UPLOAD_DIR

app = FastAPI(title="LeafCare API", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
init_db()


# ====================================================================== schemas

EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(pattern=EMAIL, max_length=200)
    password: str = Field(min_length=6, max_length=200)
    language: str = "en"


class LoginIn(BaseModel):
    email: str = Field(pattern=EMAIL, max_length=200)
    password: str


class ProfileIn(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=120)
    language: str | None = None


class AnswerIn(BaseModel):
    answer: str   # yes | no | not sure


class FeedbackIn(BaseModel):
    feedback: str  # helpful | not_helpful


class ExpertReplyIn(BaseModel):
    disease: str = Field(min_length=1, max_length=120)   # class name or "other"
    reply: str = Field(min_length=5, max_length=4000)


class RoleIn(BaseModel):
    role: str


class BannedIn(BaseModel):
    text: str


# ====================================================================== helpers

def user_out(u: User):
    return {"id": u.id, "name": u.name, "email": u.email, "role": u.role, "language": u.language}


def top_list(classes, probs, k=3):
    p = np.array(probs)
    return [{"label": classes[i], "name": readable(classes[i]), "prob": round(float(p[i]), 4)}
            for i in p.argsort()[::-1][:k]]


def localize(d: Diagnosis, lang: str, db: Session):
    """Translate the question and advice once per language and cache them in the state."""
    s = d.state
    if lang == "en" or not llm_available():
        return s
    cache = s.setdefault("i18n", {}).setdefault(lang, {})
    changed = False

    def put(key, text):
        # Only cache a real translation: if Groq failed, translate() returns the English text,
        # and caching that would keep this diagnosis in English forever.
        nonlocal changed
        out = translate(text, lang)
        if out and out != text:
            cache[key] = out
            changed = True

    if s.get("pending") and f"q:{s['pending']['symptom']}" not in cache:
        put(f"q:{s['pending']['symptom']}", s["pending"]["question"])
    if s.get("advice") and "advice" not in cache:
        put("advice", s["advice"])
    if d.expert_reply and "expert" not in cache:
        put("expert", d.expert_reply)
    if changed:
        d.state = s
        db.commit()
    return s


def diagnosis_out(d: Diagnosis, lang="en", db=None, with_user=False):
    s = localize(d, lang, db) if db is not None else d.state
    tr = s.get("i18n", {}).get(lang, {})
    pend = s.get("pending")
    out = {
        "id": d.id, "status": d.status, "road": d.road, "demo": s.get("demo", False),
        "created_at": d.created_at.isoformat() if d.created_at else None,
        "image_url": f"/api/diagnoses/{d.id}/image?kind=photo",
        "heatmap_url": f"/api/diagnoses/{d.id}/image?kind=heatmap" if d.heatmap_file else None,
        "agree": s.get("agree"),
        "per_model": {m: readable(c) for m, c in s.get("per_model", {}).items()},
        "start_top": top_list(s["classes"], s["start_probs"]),
        "top": top_list(s["classes"], s["probs"]),
        "thresholds": s.get("thresholds"),
        "question": ({"text": tr.get(f"q:{pend['symptom']}", pend["question"]), "info_gain": pend["info_gain"],
                      "number": len(s.get("questions", [])) + 1, "max": ml_config.MAX_QUESTIONS} if pend else None),
        "questions": s.get("questions", []),
        "disease": readable(d.disease) if d.disease else None,
        "confidence": d.confidence,
        "advice": tr.get("advice", s.get("advice")),
        "check": s.get("check"),
        "sources": sorted({c["source"] for c in s.get("context", [])}),
        "expert_disease": readable(d.expert_disease) if d.expert_disease and d.expert_disease != "other" else d.expert_disease,
        "expert_reply": tr.get("expert", d.expert_reply),
        "feedback": d.feedback,
    }
    if with_user and d.user:
        out["farmer"] = {"name": d.user.name, "email": d.user.email}
    return out


def save_result(d: Diagnosis, state: dict):
    d.state = state
    d.status = state["status"]
    d.road = state["road"]
    if state["status"] == "answered":
        p = np.array(state["probs"])
        d.disease = state.get("disease")
        d.confidence = round(float(p.max()), 4)


def get_own(db, user, diag_id) -> Diagnosis:
    d = db.get(Diagnosis, diag_id)
    if not d or (d.user_id != user.id and user.role not in ("expert", "admin")):
        raise HTTPException(404, "Diagnosis not found.")
    return d


# ====================================================================== health

@app.get("/api/health")
def health():
    det = get_detector()
    return {"ok": True, "demo_mode": det.demo, "llm": llm_available(),
            "models": list(det.models), "classes": [readable(c) for c in det.classes],
            "languages": LANGUAGES}


# ====================================================================== auth

@app.post("/api/auth/register")
def register(body: RegisterIn, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(400, "An account with this email already exists.")
    u = User(name=body.name.strip(), email=body.email.lower(), password_hash=hash_password(body.password),
             role="farmer", language=body.language if body.language in LANGUAGES else "en")
    db.add(u)
    db.commit()
    return {"token": create_token(u), "user": user_out(u)}


@app.post("/api/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.email == body.email.lower()).first()
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Wrong email or password.")
    return {"token": create_token(u), "user": user_out(u)}


@app.get("/api/auth/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@app.patch("/api/auth/me")
def update_me(body: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.name:
        user.name = body.name.strip()
    if body.language:
        if body.language not in LANGUAGES:
            raise HTTPException(400, "Unsupported language.")
        user.language = body.language
    db.commit()
    return user_out(user)


# ====================================================================== diagnoses (farmer)

@app.post("/api/diagnoses")
async def create_diagnosis(file: UploadFile = File(...), user: User = Depends(current_user),
                           db: Session = Depends(get_db)):
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(413, f"Photo is too large (max {MAX_UPLOAD_MB} MB).")
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGB")   # re-encoding also strips location data (EXIF)
    except (UnidentifiedImageError, OSError):
        raise HTTPException(400, "Please upload a photo (JPG or PNG).")
    img.thumbnail((1024, 1024))
    name = uuid.uuid4().hex
    photo = f"{name}.jpg"
    img.save(os.path.join(UPLOAD_DIR, photo), "JPEG", quality=90)
    heat = f"{name}_cam.png"
    try:
        state = pipeline.start(os.path.join(UPLOAD_DIR, photo), os.path.join(UPLOAD_DIR, heat))
    except Exception as e:
        raise HTTPException(502, f"The diagnosis service failed, please try again. ({type(e).__name__})")
    d = Diagnosis(user_id=user.id, image_file=photo,
                  heatmap_file=heat if os.path.exists(os.path.join(UPLOAD_DIR, heat)) else None)
    save_result(d, state)
    db.add(d)
    db.commit()
    return diagnosis_out(d, user.language, db)


@app.post("/api/diagnoses/{diag_id}/answer")
def answer_question(diag_id: int, body: AnswerIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = get_own(db, user, diag_id)
    if d.user_id != user.id:
        raise HTTPException(403, "Only the farmer who uploaded the photo can answer.")
    try:
        state = pipeline.answer(d.state, body.answer.strip().lower())
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(502, f"The diagnosis service failed, please try again. ({type(e).__name__})")
    save_result(d, state)
    db.commit()
    return diagnosis_out(d, user.language, db)


@app.get("/api/diagnoses")
def list_diagnoses(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.query(Diagnosis).filter(Diagnosis.user_id == user.id).order_by(Diagnosis.created_at.desc()).limit(100)
    return [diagnosis_out(d) for d in rows]


@app.get("/api/diagnoses/{diag_id}")
def get_diagnosis(diag_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = get_own(db, user, diag_id)
    return diagnosis_out(d, user.language, db, with_user=user.role in ("expert", "admin"))


@app.get("/api/diagnoses/{diag_id}/image")
def diagnosis_image(diag_id: int, kind: str = "photo", user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = get_own(db, user, diag_id)
    f = d.heatmap_file if kind == "heatmap" else d.image_file
    if not f or not os.path.exists(os.path.join(UPLOAD_DIR, f)):
        raise HTTPException(404, "Image not found.")
    return FileResponse(os.path.join(UPLOAD_DIR, f))

# New endpoint: generate PDF report for a diagnosis
@app.get("/api/diagnoses/{diag_id}/report")
def diagnosis_report(diag_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = get_own(db, user, diag_id)
    # Generate PDF using reportlab
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    import tempfile
    
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
    c = canvas.Canvas(tmp.name, pagesize=A4)
    width, height = A4
    y = height - 50
    c.setFont("Helvetica-Bold", 20)
    c.drawString(50, y, "LeafCare diagnosis report")
    y -= 30
    c.setFont("Helvetica", 12)
    c.drawString(50, y, f"Date: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
    y -= 20
    # Photo
    photo_path = os.path.join(UPLOAD_DIR, d.image_file) if d.image_file else None
    if photo_path and os.path.exists(photo_path):
        try:
            img = ImageReader(photo_path)
            iw, ih = img.getSize()
            scale = min(200 / iw, 200 / ih)
            c.drawImage(img, 50, y - ih * scale, width=iw * scale, height=ih * scale)
            y -= ih * scale + 10
        except Exception:
            pass
    # Heatmap
    if d.heatmap_file:
        heat_path = os.path.join(UPLOAD_DIR, d.heatmap_file)
        if os.path.exists(heat_path):
            try:
                img = ImageReader(heat_path)
                iw, ih = img.getSize()
                scale = min(200 / iw, 200 / ih)
                c.drawImage(img, 260, y + ih * scale + 10, width=iw * scale, height=ih * scale)
            except Exception:
                pass
    y -= 20
    c.drawString(50, y, f"Status: {d.status}")
    y -= 15
    c.drawString(50, y, f"Diagnosis: {d.disease if d.disease else 'N/A'}")
    y -= 15
    c.drawString(50, y, f"Confidence: {d.confidence if d.confidence else 'N/A'}")
    y -= 15
    # Model votes
    votes = d.state.get('per_model', {})
    c.drawString(50, y, "Model votes:")
    y -= 15
    for model, cls in votes.items():
        c.drawString(60, y, f"{model}: {cls}")
        y -= 12
    # Q&A
    qas = d.state.get('questions', [])
    if qas:
        c.drawString(50, y, "Questions and answers:")
        y -= 15
        for qa in qas:
            q = qa.get('question', '')
            a = qa.get('answer', '')
            c.drawString(60, y, f"Q: {q}")
            y -= 12
            c.drawString(60, y, f"A: {a}")
            y -= 12
    # Advice
    advice = d.state.get('advice', '')
    c.drawString(50, y, "Advice:")
    y -= 15
    for line in str(advice).split('\n'):
        c.drawString(60, y, line)
        y -= 12
    # Sources
    sources = sorted({c["source"] for c in d.state.get('context', [])})
    if sources:
        c.drawString(50, y, "Sources:")
        y -= 15
        for src in sources:
            c.drawString(60, y, src)
            y -= 12
    # Expert reply
    if d.expert_reply:
        c.drawString(50, y, "Expert reply:")
        y -= 15
        for line in str(d.expert_reply).split('\n'):
            c.drawString(60, y, line)
            y -= 12
    c.showPage()
    c.save()
    filename = f"leafcare_report_{d.id}.pdf"
    return FileResponse(tmp.name, media_type="application/pdf", filename=filename)


@app.post("/api/diagnoses/{diag_id}/feedback")
def feedback(diag_id: int, body: FeedbackIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = get_own(db, user, diag_id)
    if body.feedback not in ("helpful", "not_helpful"):
        raise HTTPException(400, "Feedback must be 'helpful' or 'not_helpful'.")
    d.feedback = body.feedback
    db.commit()
    return {"ok": True}


# ====================================================================== expert queue

@app.get("/api/expert/queue")
def expert_queue(status: str = "open", user: User = Depends(require_role("expert", "admin")),
                 db: Session = Depends(get_db)):
    q = db.query(Diagnosis)
    q = q.filter(Diagnosis.status == "abstained") if status == "open" else q.filter(Diagnosis.status == "expert_answered")
    return [diagnosis_out(d, with_user=True) for d in q.order_by(Diagnosis.created_at.asc()).limit(200)]


@app.post("/api/expert/{diag_id}/reply")
def expert_reply(diag_id: int, body: ExpertReplyIn, user: User = Depends(require_role("expert", "admin")),
                 db: Session = Depends(get_db)):
    d = db.get(Diagnosis, diag_id)
    if not d or d.status not in ("abstained", "expert_answered"):
        raise HTTPException(404, "Case not found in the expert queue.")
    classes = d.state.get("classes", [])
    if body.disease != "other" and body.disease not in classes:
        raise HTTPException(400, "Choose a disease from the list or 'other'.")
    d.expert_disease, d.expert_reply, d.expert_id = body.disease, body.reply.strip(), user.id
    d.status = "expert_answered"
    s = d.state
    s.get("i18n", {}).clear()  # re-translate the new reply
    d.state = s
    db.commit()
    return diagnosis_out(d, with_user=True)


@app.get("/api/meta/classes")
def classes(user: User = Depends(current_user)):
    det = get_detector()
    return [{"label": c, "name": readable(c)} for c in det.classes]


# ====================================================================== admin

@app.get("/api/admin/stats")
def stats(user: User = Depends(require_role("admin", "expert")), db: Session = Depends(get_db)):
    rows = db.query(Diagnosis).all()
    since = datetime.now(timezone.utc) - timedelta(days=13)
    days = Counter()
    for d in rows:
        t = d.created_at if d.created_at.tzinfo else d.created_at.replace(tzinfo=timezone.utc)
        if t >= since:
            days[t.date().isoformat()] += 1
    timeline = [{"day": (since + timedelta(days=i)).date().isoformat(),
                 "count": days.get((since + timedelta(days=i)).date().isoformat(), 0)} for i in range(14)]
    asked = [len(d.state.get("questions", [])) for d in rows if d.road == "unsure"]
    return {
        "total": len(rows),
        "users": db.query(User).count(),
        "by_status": dict(Counter(d.status for d in rows)),
        "by_road": dict(Counter(d.road for d in rows)),
        "by_disease": dict(Counter(readable(d.disease) for d in rows if d.disease).most_common(10)),
        "avg_questions_when_unsure": round(float(np.mean(asked)), 2) if asked else 0,
        "feedback": dict(Counter(d.feedback for d in rows if d.feedback)),
        "open_expert_cases": sum(d.status == "abstained" for d in rows),
        "timeline": timeline,
    }


@app.get("/api/admin/docs")
def list_docs(user: User = Depends(require_role("admin"))):
    out = []
    for f in sorted(os.listdir(ml_config.KNOWLEDGE_DIR)):
        if f.endswith((".md", ".txt")):
            p = os.path.join(ml_config.KNOWLEDGE_DIR, f)
            first = open(p, encoding="utf-8").readline().lstrip("# ").strip()
            out.append({"file": f, "title": first, "size": os.path.getsize(p)})
    return out


@app.post("/api/admin/docs")
async def upload_doc(file: UploadFile = File(...), user: User = Depends(require_role("admin"))):
    raw = await file.read()
    base = os.path.splitext(os.path.basename(file.filename or "doc"))[0]
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in base)[:60] or "doc"
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext in (".md", ".txt"):
        text = raw.decode("utf-8", errors="replace")
    elif ext == ".pdf":
        from pypdf import PdfReader
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(raw)).pages)
        if not text.strip():
            raise HTTPException(400, "No text found in this PDF (it may be a scanned image).")
        text = f"# {base}\n\nSOURCE: {file.filename}\n\n{text}"
    else:
        raise HTTPException(400, "Upload a .md, .txt or .pdf file.")
    with open(os.path.join(ml_config.KNOWLEDGE_DIR, f"{safe}.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    reload_knowledge()
    return {"ok": True, "file": f"{safe}.md"}


@app.delete("/api/admin/docs/{name}")
def delete_doc(name: str, user: User = Depends(require_role("admin"))):
    path = os.path.join(ml_config.KNOWLEDGE_DIR, os.path.basename(name))
    if not os.path.exists(path):
        raise HTTPException(404, "Document not found.")
    os.remove(path)
    reload_knowledge()
    return {"ok": True}


@app.get("/api/admin/banned")
def get_banned(user: User = Depends(require_role("admin"))):
    return {"text": open(ml_config.BANNED_LIST, encoding="utf-8").read()}


@app.put("/api/admin/banned")
def put_banned(body: BannedIn, user: User = Depends(require_role("admin"))):
    with open(ml_config.BANNED_LIST, "w", encoding="utf-8") as fh:
        fh.write(body.text)
    return {"ok": True}


@app.get("/api/admin/users")
def list_users(user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    return [user_out(u) for u in db.query(User).order_by(User.created_at.desc()).all()]


@app.patch("/api/admin/users/{user_id}/role")
def set_role(user_id: int, body: RoleIn, user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    if body.role not in ("farmer", "expert", "admin"):
        raise HTTPException(400, "Role must be farmer, expert or admin.")
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found.")
    if u.id == user.id and body.role != "admin":
        raise HTTPException(400, "You cannot remove your own admin role.")
    u.role = body.role
    db.commit()
    return user_out(u)


# ====================================================================== export expert labels (admin)

@app.get("/api/admin/export-labels")
def export_labels(user: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    """Zip of expert-answered cases: one folder per expert label (same names as the
    training folders, e.g. Tomato___Early_blight, or "other") + labels.csv.
    These photos can be added to the training data to retrain the models."""
    import csv
    import zipfile

    from fastapi.responses import Response

    rows = (db.query(Diagnosis).filter(Diagnosis.status == "expert_answered")
            .order_by(Diagnosis.created_at.asc()).all())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        table = io.StringIO()
        w = csv.writer(table)
        w.writerow(["diagnosis_id", "image_file", "expert_label", "model_prediction",
                    "model_confidence", "road", "created_at"])
        for d in rows:
            label = d.expert_disease or "other"
            folder = "".join(ch if ch.isalnum() or ch in " _-" else "_" for ch in label)
            s = d.state
            probs = np.array(s.get("probs") or [0.0])
            classes = s.get("classes") or []
            prediction = classes[int(probs.argmax())] if classes else ""
            arcname = f"{folder}/{d.id}_{d.image_file}" if d.image_file else ""
            src = os.path.join(UPLOAD_DIR, d.image_file or "")
            if d.image_file and os.path.exists(src):
                z.write(src, arcname)
            w.writerow([d.id, arcname, label, prediction, round(float(probs.max()), 4), d.road,
                        d.created_at.isoformat() if d.created_at else ""])
        z.writestr("labels.csv", table.getvalue())
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="leafcare_expert_labels.zip"'})


# ====================================================================== serve the built React app (optional)

DIST = os.path.join(os.path.dirname(BASE_DIR), "frontend", "dist")
if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        f = os.path.realpath(os.path.join(DIST, path))
        if path and f.startswith(os.path.realpath(DIST) + os.sep) and os.path.isfile(f):
            return FileResponse(f)
        return FileResponse(os.path.join(DIST, "index.html"))
