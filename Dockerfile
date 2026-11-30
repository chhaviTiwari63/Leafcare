# LeafCare: one container = FastAPI backend + built React frontend + the 3 trained models.
# Built and run by Hugging Face Spaces (Docker SDK, port 7860).

# ---------- 1) build the React frontend ----------
FROM node:20-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---------- 2) Python backend ----------
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Hugging Face runs the container as user id 1000
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR $HOME/app

# CPU-only PyTorch first (much smaller than the default GPU build), then the rest
COPY --chown=user backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir --user torch torchvision --index-url https://download.pytorch.org/whl/cpu \
 && pip install --no-cache-dir --user -r backend/requirements.txt psycopg2-binary

COPY --chown=user backend/ backend/
COPY --chown=user --from=web /web/dist frontend/dist

WORKDIR $HOME/app/backend
EXPOSE 7860
# bootstrap: create tables + the admin account from ADMIN_EMAIL / ADMIN_PASSWORD secrets
CMD ["sh", "-c", "python -m app.bootstrap && uvicorn app.main:app --host 0.0.0.0 --port 7860"]
