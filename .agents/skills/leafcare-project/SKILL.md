---
name: leafcare-project
description: Rules and architecture for the LeafCare tomato leaf disease app (FastAPI + React). Use for any change to this project.
---

# LeafCare project rules

LeafCare is the full-stack implementation of the research paper
"Enhancing Plant Leaf Disease Detection Using Deep Learning Approaches for Sustainable Agriculture".
The app must behave exactly like the system described in the paper.

## The research pipeline (do NOT change its logic without being asked)
1. Three CNNs (ConvNeXt-Tiny, EfficientNet-B0, ResNet-50) -> temperature-scaled softmax -> averaged (ensemble) + agreement. File: backend/ml/detector.py, backend/ml/core.py
2. Router agent: unknown if max prob < thresholds.unknown; sure if all models agree and max prob >= thresholds.sure; otherwise unsure. Thresholds come from outputs/router.json (tuned on validation data in Colab). File: core.route
3. Question agent (unsure road): RAG retrieves symptom passages for top-3 diseases; only symptoms found there are allowed; pick the highest information-gain yes/no question. Max 3 questions. File: backend/ml/agents.py
4. Bayes update with the farmer's answer using knowledge/symptom_table.csv. Answer when posterior >= 0.80, else abstain.
5. Advisor agent: LLM writes advice ONLY from retrieved text, IPM order (cultural, biological, chemical last). Without an LLM key, the document's Management section is shown directly.
6. Checker agent: removes banned pesticides (knowledge/banned_pesticides.txt) and, with an LLM, unsupported sentences; one rewrite max.
7. Abstained cases go to the expert queue; expert labels are stored for future retraining.

## Architecture
- backend/app: FastAPI (main.py routes, db.py SQLAlchemy models, auth.py JWT + PBKDF2 passwords)
- backend/ml: the research pipeline (pipeline.start / pipeline.answer drive the agents step by step)
- frontend: React + Vite + react-router, plain CSS (src/styles.css). API calls go through src/api.js.
- Demo mode: if backend/outputs/{convnext_tiny,efficientnet_b0,resnet50}.pt or router.json are missing, DemoDetector gives FAKE predictions and the UI shows a warning. Never hide that warning.

## Coding rules
- Keep farmer-facing text in simple English; translation is done by ml/llm.translate.
- Every new endpoint needs auth (current_user or require_role) and input validation.
- Never store or log passwords or the GROQ_API_KEY. Secrets come from environment variables.
- After backend changes run: cd backend && python -m pytest -q  (tests in backend/tests)
- After frontend changes run: cd frontend && npm run build
