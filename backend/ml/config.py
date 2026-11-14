"""Settings for the ML pipeline. Same values as the research code, so the app
behaves exactly like the system described in the paper."""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # backend/

# ---------- Trained models (copy these from Google Drive after Colab training) ----------
OUTPUTS_DIR = os.path.join(BASE_DIR, "outputs")
MODELS_DIR = os.path.join(OUTPUTS_DIR, "models")          # convnext_tiny.pt, efficientnet_b0.pt, resnet50.pt
ROUTER_FILE = os.path.join(OUTPUTS_DIR, "router.json")    # thresholds + temperatures + classes
MODELS = ["convnext_tiny", "efficientnet_b0", "resnet50"]
IMG_SIZE = 224

# ---------- Router / questions (same as research code) ----------
MAX_QUESTIONS = 3
MIN_QUESTIONS_WHEN_UNSURE = 1      # unsure road always asks at least one question
POSTERIOR_ANSWER_THRESHOLD = 0.80
DEFAULT_THRESHOLDS = {"unknown": 0.45, "sure": 0.90}      # used only in demo mode

# ---------- Knowledge base / RAG ----------
KNOWLEDGE_DIR = os.path.join(BASE_DIR, "knowledge", "docs")
SYMPTOM_TABLE = os.path.join(BASE_DIR, "knowledge", "symptom_table.csv")
SYMPTOM_QUESTIONS = os.path.join(BASE_DIR, "knowledge", "symptom_questions.csv")
BANNED_LIST = os.path.join(BASE_DIR, "knowledge", "banned_pesticides.txt")
INDEX_DIR = os.path.join(OUTPUTS_DIR, "rag_index")
EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
TOP_K = 4

# ---------- LLM (optional: without a key the app still works, see agents.py) ----------
LLM_BACKEND = os.getenv("LLM_BACKEND", "groq")             # "groq" or "ollama"
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")

# Classes the models were trained on, used in demo mode before router.json exists
DEMO_CLASSES = [
    "Tomato___Bacterial_spot", "Tomato___Early_blight", "Tomato___Late_blight",
    "Tomato___Leaf_Mold", "Tomato___Septoria_leaf_spot",
    "Tomato___Spider_mites Two-spotted_spider_mite",
    "Tomato___Tomato_Yellow_Leaf_Curl_Virus", "Tomato___healthy",
]
