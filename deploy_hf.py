"""Upload LeafCare to a Hugging Face Docker Space.

Run from the project folder (leafcare/leafcare) with the backend .venv active:
    pip install huggingface_hub
    python deploy_hf.py YOUR_HF_USERNAME/leafcare            (add --dry-run to only check)

It copies only what the server needs (no .venv, node_modules, database or .env),
including your trained model files, and writes the Space's README header.
"""
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
SKIP_DIRS = {".venv", "node_modules", "__pycache__", ".pytest_cache", ".git", "dist", "data",
             "rag_index", "tests", "sample_leaves", ".agents"}
SKIP_FILES = {".env"}

SPACE_README = """---
title: LeafCare
emoji: 🌿
colorFrom: green
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# LeafCare: tomato leaf disease assistant

Three CNNs (ConvNeXt-Tiny, EfficientNet-B0, ResNet-50) with an uncertainty router:
sure cases get grounded advice, unsure cases get RAG-chosen yes/no questions with a
Bayes update, and unknown cases go to an expert.
"""


def stage(dest):
    for part in ("backend", "frontend"):
        for root, dirs, files in os.walk(os.path.join(ROOT, part)):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in files:
                if f in SKIP_FILES or f.endswith((".pyc", ".bak")):
                    continue
                src = os.path.join(root, f)
                rel = os.path.relpath(src, ROOT)
                os.makedirs(os.path.dirname(os.path.join(dest, rel)), exist_ok=True)
                shutil.copy2(src, os.path.join(dest, rel))
    for f in ("Dockerfile", ".dockerignore"):
        shutil.copy2(os.path.join(ROOT, f), os.path.join(dest, f))
    with open(os.path.join(dest, "README.md"), "w", encoding="utf-8") as fh:
        fh.write(SPACE_README)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if not args or "/" not in args[0]:
        sys.exit("Usage: python deploy_hf.py YOUR_HF_USERNAME/leafcare [--dry-run]")
    repo_id = args[0]

    needed = ["backend/outputs/models/convnext_tiny.pt", "backend/outputs/models/efficientnet_b0.pt",
              "backend/outputs/models/resnet50.pt", "backend/outputs/router.json",
              "Dockerfile", ".dockerignore", "backend/app/bootstrap.py"]
    missing = [p for p in needed if not os.path.exists(os.path.join(ROOT, p))]
    if missing:
        sys.exit(f"Missing files: {missing}")

    tmp = tempfile.mkdtemp(prefix="leafcare_space_")
    stage(tmp)
    total = 0
    for root, _, files in os.walk(tmp):
        for f in files:
            total += os.path.getsize(os.path.join(root, f))
    count = sum(len(f) for _, _, f in os.walk(tmp))
    print(f"Prepared {count} files, {total / 1e6:.0f} MB, in {tmp}")
    if os.path.exists(os.path.join(tmp, "backend", ".env")):
        sys.exit("Refusing to upload: backend/.env would be published")
    if dry:
        print("Dry run: nothing uploaded.")
        return

    from huggingface_hub import HfApi
    api = HfApi()
    api.create_repo(repo_id, repo_type="space", space_sdk="docker", exist_ok=True)
    print("Uploading (the model files take a few minutes)...")
    api.upload_folder(folder_path=tmp, repo_id=repo_id, repo_type="space",
                      commit_message="Deploy LeafCare")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"Done. Open https://huggingface.co/spaces/{repo_id} and watch the build logs.")


if __name__ == "__main__":
    main()
