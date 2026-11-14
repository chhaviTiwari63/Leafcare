import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # backend/
DATA_DIR = os.path.join(BASE_DIR, "data")
UPLOAD_DIR = os.path.join(DATA_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{os.path.join(DATA_DIR, 'leafcare.db')}")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-secret-change-me-before-deploying-0123456789")
if "dev-only" in SECRET_KEY:
    print("[settings] WARNING: using the development SECRET_KEY. Set SECRET_KEY before deploying.")
TOKEN_DAYS = int(os.getenv("TOKEN_DAYS", "7"))
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "8"))
