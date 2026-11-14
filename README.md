# LeafCare: tomato leaf disease assistant

Full-stack implementation of the research paper *Enhancing Plant Leaf Disease Detection Using Deep Learning Approaches for Sustainable Agriculture*.

**What it does:**
- **Three models:** ConvNeXt-Tiny, EfficientNet-B0 and ResNet-50 check the leaf photo.
- **Router:** decides sure / unsure / unknown.
- **Unsure cases:** RAG picks the best yes/no question and the farmer's answer updates the diagnosis with Bayes' rule.
- **Unknown cases:** go to an expert.
- **Advice:** comes from trusted documents only (IPM order) and is checked for banned pesticides.

## Run locally

**Make sure a `.env` file exists in `backend/` (e.g., `GROQ_API_KEY=...`).**

**Backend** (Python 3.10+):
```
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.create_user --name Admin --email admin@example.com --password admin123 --role admin
uvicorn app.main:app --reload                             # http://localhost:8000/docs
```

**Frontend** (Node 18+):
```
cd frontend
npm install
npm run dev                                               # http://localhost:5173
```

## Use your trained models (turns off demo mode)
From Google Drive (`leaf-rag-agent/outputs/`), copy into `backend/outputs/`:
- `models/convnext_tiny.pt`, `models/efficientnet_b0.pt`, `models/resnet50.pt`
- `router.json` (made by `step3_evaluate.py`)

Restart the backend. The yellow "demo mode" banner disappears.

## Optional
- `GROQ_API_KEY`: LLM-written advice, sentence-by-sentence grounding check, and translation (Hindi and others).
- `pip install sentence-transformers`: meaning-based RAG search in addition to keyword search.

## Tests
`cd backend && python -m pytest -q` · `cd frontend && npm run build`

## Roles
- **Farmer** (anyone who signs up)
- **Expert** and **Admin**: an admin sets roles on the Admin → Users page, or create them with `python -m app.create_user`.
