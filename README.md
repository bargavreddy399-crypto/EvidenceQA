# EvidenceQA

**Retrieval-Augmented Extractive Question Answering with Evidence-Based Hallucination Detection**

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![License](https://img.shields.io/badge/Academic-B.Tech%20Major%20Project-4f46e5)](#)

EvidenceQA is a lightweight, dual-mode full-stack AI research application built as a final-year B.Tech major project. It runs smoothly on standard laptops (Intel Core i5, 16 GB RAM, no dedicated GPU, Windows 11) with **no Docker required locally, no paid APIs, no credit card, and no local PyTorch/TensorFlow installation**.

---

## System Architecture

```mermaid
flowchart TB
    subgraph Local["Local Laptop (Windows 11, CPU Only)"]
        UI["React 18 + Vite + Tailwind CSS<br/>(13 Pages, Light/Dark Mode)"]
        API["FastAPI Backend + SQLAlchemy<br/>(JWT Auth, REST APIs)"]
        DB[("SQLite Database<br/>10 Normalized Tables")]
        RET["TF-IDF & Okapi BM25<br/>(k1=1.5, b=0.75)"]
        HEUR["Heuristic Sentence Extractor<br/>(Non-AI Fallback)"]
    end

    subgraph Colab["Google Colab (Free T4 GPU — Manual Batch Workflow)"]
        BATCH["Single-Cell Batch Processor<br/>(Export JSON -> Run -> Import JSON)"]
        BERT["BERT-Large SQuAD QA"]
        NLI["DeBERTa-v3 MNLI Verifier"]
    end

    subgraph HFSpace["Optional: Hugging Face Spaces (Free CPU)"]
        HFAPI["hf_space/ FastAPI Server<br/>DistilBERT QA + MiniLM NLI"]
    end

    UI <-->|"REST JSON + JWT"| API
    API <--> DB
    API --> RET
    API --> HEUR
    API -.->|"Export/Import JSON (No Tunnel)"| BATCH
    BATCH --> BERT
    BATCH --> NLI
    API -.->|"Opt-In Consent + X-API-Key"| HFAPI
```

---

## Preliminary Evaluation Metrics (Actual Imported Colab Runs)

> **Integrity Note:** All values below come verbatim from real Google Colab executions of [`notebooks/EvidenceQA_Research_Evaluation.ipynb`](notebooks/EvidenceQA_Research_Evaluation.ipynb). The NLI verification run used **MNLI (`validation_matched`)** mapped to EvidenceQA's 3-label schema — it is **not** an evaluation on the actual **FEVER** dataset.

### 1. Retrieval Benchmark — SQuAD v1.1 (`n = 200`, 192 unique passages)
| Metric | TF-IDF (Sublinear, L2) | Okapi BM25 (`k1=1.5, b=0.75`) |
|--------|------------------------|-------------------------------|
| Precision@1 | 81.50% | **85.00%** |
| Recall@1 | 81.50% | **85.00%** |
| Precision@5 | 19.00% | **19.10%** |
| Recall@5 | 95.00% | **95.50%** |
| Precision@10 | **9.80%** | 9.75% |
| Recall@10 | **98.00%** | 97.50% |
| MRR | 88.03% | **89.66%** |

### 2. Extractive QA Benchmark — SQuAD v1.1 (`n = 200`)
Model: `bert-large-uncased-whole-word-masking-finetuned-squad`
| Context Source | Exact Match (EM) | Token F1 Score |
|----------------|------------------|----------------|
| Gold Context | **84.50%** | **91.00%** |
| Retrieved Context (BM25 Top-1) | 72.00% | 78.13% |

### 3. NLI Verification Benchmark — MNLI `validation_matched` (`n = 300`, **not FEVER**)
Model: `cross-encoder/nli-deberta-v3-base` | Thresholds: `entailment >= 0.60`, `contradiction >= 0.60`, `margin >= 0.10`
- **Accuracy:** `90.00%` | **Macro Precision:** `90.37%` | **Macro Recall:** `90.17%` | **Macro F1:** `89.96%`
- **Confusion Matrix (Rows = True, Cols = Pred):**
  - `SUPPORTED`: `[88, 2, 16]`
  - `CONTRADICTED`: `[1, 96, 3]`
  - `INSUFFICIENT_EVIDENCE`: `[1, 7, 86]`

---

## Operating Modes & Honest Colab Batch Integration

1. **Lightweight Mode (Default — 100% Local):**
   - Full auth, PDF/DOCX/TXT/pasted-text ingestion (max 5 MB), TF-IDF & BM25 retrieval, side-by-side comparison, heuristic sentence ranking (explicitly labeled **Non-AI**), history, and Research Analytics.
   - Explicitly displays **`AI verification unavailable`** whenever real NLI inference is not connected.
2. **Colab Batch Mode (Recommended for Free GPU — Zero Tunnels, No Credit Card):**
   - Because free Colab sessions expire and tunnels like ngrok drop unpredictably, EvidenceQA includes a **manual, reliable batch JSON workflow**:
     1. Ask a question locally → click **Export AI Request** (`evidenceqa_ai_request_<id>.json`).
     2. Run `cell-009` in [`notebooks/EvidenceQA_Colab_Inference_Server.ipynb`](notebooks/EvidenceQA_Colab_Inference_Server.ipynb) using your already-loaded QA & NLI models → downloads `evidenceqa_ai_results_<id>.json`.
     3. Click **Import AI Results** in EvidenceQA → backend strictly validates question text, `passage_id`, exact substring grounding, and NLI probability sum (`~1.0`), saves to SQLite, and marks the result as **`Colab Batch Mode`**.
3. **Cloud AI Mode (Optional Live HTTP):**
   - Standalone CPU-friendly Docker app in [`hf_space/`](hf_space/) (`distilbert-base-cased-distilled-squad` + `cross-encoder/nli-MiniLM2-L6-H768`) protected by `X-API-Key` and explicit user privacy consent.

---

## Installation & Quick Start (Windows)

### Prerequisites
- Python 3.10+ (tested on Python 3.15.3)
- Node.js 18+ LTS (tested on Node v26.15.1)

### Option A: One-Click Windows Scripts
1. Double-click **`setup.bat`** — creates `.venv`, installs lightweight backend dependencies (`backend/requirements.txt`), initializes SQLite, creates `.env` from `.env.example`, and installs frontend packages (`npm.cmd install`).
2. Double-click **`start.bat`** — launches:
   - **Frontend:** http://127.0.0.1:5173
   - **Backend Swagger Docs:** http://127.0.0.1:8000/docs

### Option B: Manual Commands
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
copy .env.example .env
.\.venv\Scripts\python.exe scripts\init_db.py

cd frontend
npm.cmd install
npm.cmd run dev
```

### Run Tests & Build
```powershell
.\.venv\Scripts\python.exe -m pytest tests -v
cd frontend
npm.cmd run build
```

---

## Project Structure

```text
EvidenceQA/
├── backend/          # FastAPI API, SQLAlchemy ORM (10 tables), retrieval, heuristic extractor, PDF report
├── frontend/         # React 18 + Vite + Tailwind CSS + Lucide + Recharts (13 responsive pages)
├── hf_space/         # Optional Hugging Face Spaces CPU Docker inference server
├── ml/               # Standalone ML pipelines & pure-Python evaluation metrics
├── notebooks/        # Colab Inference Server (+ Batch Cell) & Research Evaluation notebooks
├── tests/            # Pytest suite (24 passed/skipped — mocked cloud vs live separated)
├── docs/             # Architecture UML, API docs, algorithms, report, 50 Viva Q&A, interview prep
├── scripts/          # Database init & schema verification scripts
├── uploads/          # .gitkeep only (private uploaded files gitignored)
├── .env.example      # Environment variable template (no secrets)
├── .gitignore        # Excludes .env, *.db, uploads/*, .venv/, node_modules/, dist/, model weights
├── setup.bat         # Windows first-time setup
└── start.bat         # Windows launcher
```

---

## Security & Privacy
- Passwords stored strictly as salted **`bcrypt`** hashes; protected endpoints enforce **JWT** bearer auth and per-user data isolation.
- Remote AI API keys are stored server-side only (never exposed to browser JS).
- Private documents are never transmitted externally unless the user grants explicit **Cloud AI Consent** or manually exports a question JSON.
- `.gitignore` excludes all `.env` files, keys, SQLite `*.db` databases, uploaded documents, dependencies, and caches.

---

## Documentation
- [Project Report (Abstract, Problem, Proposed System, Metrics)](docs/PROJECT_REPORT.md)
- [Architecture & UML Diagrams (Mermaid)](docs/ARCHITECTURE_AND_DIAGRAMS.md)
- [Algorithm Explanations (Simple English)](docs/ALGORITHMS.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Installation Guide](docs/INSTALLATION_GUIDE.md)
- [Google Colab Integration Guide](docs/COLAB_INTEGRATION_GUIDE.md)
- [Research Evaluation Guide](docs/RESEARCH_EVALUATION_GUIDE.md)
- [Testing Report](docs/TESTING_REPORT.md)
- [50 Viva Questions & Answers](docs/VIVA_50_QA.md)
- [Resume Bullets & 2-Minute Interview Explanation](docs/RESUME_AND_INTERVIEW.md)
