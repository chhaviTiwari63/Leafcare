"""Create an admin or expert account from the command line (run from the backend folder):

    python -m app.create_user --name "Admin" --email admin@example.com --password secret123 --role admin
"""
import argparse

from .auth import hash_password
from .db import SessionLocal, User, init_db

ap = argparse.ArgumentParser()
ap.add_argument("--name", required=True)
ap.add_argument("--email", required=True)
ap.add_argument("--password", required=True)
ap.add_argument("--role", default="admin", choices=["farmer", "expert", "admin"])
a = ap.parse_args()

init_db()
db = SessionLocal()
u = db.query(User).filter(User.email == a.email.lower()).first()
if u:
    u.role, u.password_hash = a.role, hash_password(a.password)
    print(f"Updated {a.email}: role={a.role}")
else:
    db.add(User(name=a.name, email=a.email.lower(), password_hash=hash_password(a.password), role=a.role))
    print(f"Created {a.email}: role={a.role}")
db.commit()
