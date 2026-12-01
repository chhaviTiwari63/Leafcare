# 🌿 LeafCare

**Enhancing Plant Leaf Disease Detection Using Deep Learning Approaches for Sustainable Agriculture**

LeafCare is a full-stack web app that diagnoses tomato leaf diseases from a photo and gives safe, trusted treatment advice. Most leaf-disease apps always give an answer, even when they are wrong. LeafCare **knows when it isn't sure**: it asks the farmer simple yes/no questions or sends the case to an agriculture expert instead of guessing.

It implements the method from our research paper: an **uncertainty-gated agentic RAG pipeline** built on a three-CNN ensemble.

> B.Tech Computer Science project, Galgotias University
> Student: Chhavi Tiwari · Guide: *[Guide's name]*
> Paper: *[Paper title, journal or conference, year]*

---

## The problem

Deep learning models score close to 100% on lab photos (single leaf, plain background) but fail on real field photos.

| Our three models | Lab test set (PlantVillage) | Real field photos (PlantDoc) |
|---|---|---|
| ConvNeXt-Tiny, EfficientNet-B0, ResNet-50 | **99.4 – 99.8%** accuracy | **31 – 34%** accuracy |

An app that always answers gives confident but wrong advice on most field photos, which can mean the wrong pesticide and lost crops.

## Our approach

<p align="center"><b>Photo → 3 CNNs → Router agent → Sure / Unsure / Unknown</b></p>

```
                       ┌──────────────── Sure ─────────────────► Advisor agent ─► Checker agent ─► Advice
 Leaf photo ─► 3 CNNs ─┤
 (ensemble +           ├── Unsure ─► Question agent (RAG) ─► 1–3 yes/no questions ─► Bayes update ─┐
  temperature          │                                                                             ├─► Advice or Expert
  scaling)             └── Unknown ─────────────────────────────────────────────► Expert queue ◄───┘
```

1. **Three-CNN ensemble:** ConvNeXt-Tiny, EfficientNet-B0 and ResNet-50 (ImageNet pre-trained, fine-tuned). Their probabilities are calibrated with temperature scaling and averaged, and their agreement is measured.
2. **Router agent:** uses two confidence thresholds tuned on field photos to choose a road:
   - **Sure:** confident enough to answer directly.
   - **Unsure:** asks the farmer questions first.
   - **Unknown:** does not guess; the case goes to an expert.
3. **Question agent (RAG):** looks up the symptoms of the top candidate diseases in trusted guides. It picks the yes/no question with the **highest information gain**, then updates the probabilities with **Bayes' rule** after each answer. It asks at most 3 questions and answers only when the updated probability is at least 80%.
4. **Advisor agent:** an LLM writes advice **only from retrieved documents** (BM25 search), in Integrated Pest Management order: cultural and eco-friendly steps first, chemicals last.
5. **Checker agent:** checks that each sentence is supported by the sources and **removes banned pesticides**. If no LLM is available, the app falls back to the guide's management section.
6. **Expert queue:** experts answer the cases the system refused. Their labels can be exported to retrain the models.

## Results (PlantDoc field photos)

| System | Wrong-advice rate |
|---|---|
| Ensemble that always answers | **72.1%** |
| **LeafCare (full system)** | **24.5%** |

The full system answers about **40%** of field photos itself and sends the rest to an expert. It asks **0.13** questions per photo on average. This trade-off between coverage and wrong advice is the main result of the paper.

## Features

**Farmers**
- Upload or take a photo, then get a diagnosis with top-3 probabilities
- Grad-CAM heat map ("Show where the model looked")
- Yes/no questions with large buttons, and 🔊 **read aloud**
- Advice with sources and a safety check
- Advice in Indian languages (e.g. Hindi), translated by the LLM
- **PDF report** download, history of past diagnoses, feedback

**Experts**
- A queue of cases the system refused, with the models' votes and the farmer's answers
- Reply to the farmer and save a disease label

**Admin**
- Dashboard: share of sure / unsure / unknown cases, diagnoses per day, common diseases, feedback
- Upload or delete knowledge-base documents (the search index rebuilds automatically)
- Edit the banned-pesticide list
- Manage user roles
- **Export expert labels** as a zip (one folder per disease plus `labels.csv`) for retraining

## Screenshots

| Login | Diagnose |
|---|---|
| ![Login](docs/screenshots/login.png) | ![Diagnose](docs/screenshots/diagnose.png) |
| **Unsure: question asked** | **Sure: advice** |
| ![Question](docs/screenshots/question.png) | ![Advice](docs/screenshots/advice.png) |
| **Unknown: sent to an expert** | **Admin dashboard** |
| ![Expert](docs/screenshots/unknown.png) | ![Admin](docs/screenshots/admin.png) |

## Tech stack

| Part | Technology |
|---|---|
| Models | PyTorch, timm (ConvNeXt-Tiny, EfficientNet-B0, ResNet-50), Grad-CAM |
| Agents and RAG | Python, BM25 (`rank_bm25`), Groq LLM (`llama-3.1-8b-instant`) |
| Backend | FastAPI, SQLAlchemy (SQLite), JWT login, PBKDF2 passwords, ReportLab (PDF) |
| Frontend | React, Vite, React Router, plain CSS |
| Testing | pytest |
| Training | Google Colab (GPU) |
| Hosting | Local machine exposed through a Cloudflare Tunnel |

## Datasets

- **PlantVillage (tomato):** lab photos used for training. After removing duplicates, 18,146 images split into train / validation / test sets of 11,454 / 3,340 / 3,352.
- **PlantDoc (tomato):** 746 real field photos used only for testing and for tuning the router.
- **Mosaic virus** and **Target spot** are kept out of training on purpose, so we can test whether the system says "I don't know".
- The trained models recognize **8 classes:** bacterial spot, early blight, late blight, leaf mold, Septoria leaf spot, spider mites, yellow leaf curl virus and healthy.

## Project structure

```
leafcare/
├── backend/
│   ├── app/            FastAPI app: API, database, login, PDF report, admin
│   ├── ml/             Models, router, RAG, agents, pipeline, LLM
│   ├── knowledge/      Trusted guides, symptom tables, banned pesticides
│   ├── outputs/
│   │   ├── models/     The 3 trained models (*.pt, stored with Git LFS)
│   │   └── router.json Field-tuned thresholds and temperatures
│   └── tests/          pytest tests and sample leaf photos
└── frontend/
    └── src/            React pages: Diagnose, Result, History, Expert, Admin, Settings
```

## How to run

**Requirements:** Python 3.11+, Node.js 18+, Git with **Git LFS**.

```bash
# 1. Get the code and the models
git lfs install
git clone https://github.com/chhaviTiwari63/leafcare.git
cd leafcare

# 2. Backend
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows  (Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

Create a file `backend/.env` (it is never committed):
```
SECRET_KEY=any-long-random-text
GROQ_API_KEY=your-groq-key        # optional: without it, advice comes straight from the guides
```

```bash
# 3. Create an admin account
python -m app.create_user --name "Admin" --email admin@example.com --password <strong-password> --role admin

# 4. Build the frontend
cd ../frontend
npm install
npm run build

# 5. Start the app
cd ../backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open **http://localhost:8000**.

**Public link (optional):** in a second terminal, run
`cloudflared tunnel --url http://localhost:8000` and share the `https://….trycloudflare.com` link it prints.

**Tests:**
```bash
cd backend
pytest
```

## Try it

Sample field photos are in `backend/tests/sample_leaves/` (from the PlantDoc test set):
- `7_healthy.jpg` takes the **unsure** road and asks a question.
- `8_mosaic_virus_UNKNOWN_class.jpg` is a disease the models never saw, so it should go to the expert.

## Limitations and future work

- Tomato leaves only; the models were trained on lab photos.
- The knowledge-base documents are sample text and should be replaced with official guides (ICAR, state agricultural universities).
- Next steps: retrain with expert-labelled field photos, add more crops, and build an offline mobile version.

## References

1. Hughes & Salathé, *An open access repository of images on plant health (PlantVillage)*, 2015.
2. Singh et al., *PlantDoc: A Dataset for Visual Plant Disease Detection*, CODS-COMAD 2020.
3. Mondal et al., coffee leaf disease detection with YOLOv8 and RAG.
4. Zhang et al., *Chat Demeter*.
5. Srivastava et al., *AgriTL-ViT*.
6. Güler, guava leaf disease detection.
7. Attri et al., apple disease prediction with weather data.
8. Haruna et al., onion leaf disease detection.
9. Xia et al.

*(Full citations are in the research paper.)*

## License

For academic use. The PlantDoc sample images are CC BY 4.0.
