"""Runs once when the server container starts (see Dockerfile).
- creates the database tables
- creates or updates the admin account from the ADMIN_EMAIL / ADMIN_PASSWORD secrets
- checks that the trained models are present
"""
import os

from .auth import hash_password
from .db import SessionLocal, User, init_db

init_db()

email, password = os.getenv("ADMIN_EMAIL", "").strip().lower(), os.getenv("ADMIN_PASSWORD", "")
if email and password:
    db = SessionLocal()
    u = db.query(User).filter(User.email == email).first()
    if u:
        u.role, u.password_hash = "admin", hash_password(password)
    else:
        db.add(User(name="Admin", email=email, password_hash=hash_password(password), role="admin"))
    db.commit()
    db.close()
    print(f"[bootstrap] admin account ready: {email}")
else:
    print("[bootstrap] ADMIN_EMAIL / ADMIN_PASSWORD not set: no admin account created")

if not os.getenv("SECRET_KEY"):
    print("[bootstrap] WARNING: SECRET_KEY secret is not set (logins will break after restarts)")

base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
needed = ["outputs/models/convnext_tiny.pt", "outputs/models/efficientnet_b0.pt",
          "outputs/models/resnet50.pt", "outputs/router.json"]
missing = [p for p in needed if not os.path.exists(os.path.join(base, p))]
print("[bootstrap] models:", "all present" if not missing else f"MISSING {missing} -> demo mode")
