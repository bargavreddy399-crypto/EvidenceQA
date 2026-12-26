# Resume Description & Two-Minute Interview Explanation

## Resume Bullet Points (Copy-Paste Ready)

**EvidenceQA — Retrieval-Augmented Extractive QA & Hallucination Detection**  
*React, Vite, Tailwind CSS, FastAPI, SQLAlchemy, SQLite, BERT (SQuAD), DeBERTa-v3 (MNLI)*
- Built a full-stack dual-mode document QA platform with **13 responsive UI pages**, `bcrypt` + JWT authentication, **10 normalized SQLite tables**, strict per-user isolation, and pure-Python PDF/CSV/JSON research report exports.
- Implemented independent **TF-IDF** (sublinear TF, smooth IDF, L2 norm, cosine similarity) and **Okapi BM25** (`k1=1.5, b=0.75`) retrievers plus a CPU-friendly **heuristic sentence extractor** preserving exact character offsets; evaluated on SQuAD v1.1 (`n=200`), achieving **85.00% Recall@1 / 89.66% MRR** (BM25) vs **81.50% / 88.03%** (TF-IDF).
- Integrated **BERT-large SQuAD extractive QA** (`84.50% EM / 91.00% F1` gold context; `72.00% EM / 78.13% F1` BM25 retrieved context) and **DeBERTa-v3 MNLI** 3-class hallucination verification (`90.00% accuracy / 89.96% Macro F1`, `n=300`, `validation_matched`) via a strictly validated Colab batch JSON workflow and an optional Dockerized Hugging Face Spaces CPU server.
- Enforced strict grounding & privacy controls: rejects ungrounded answer spans on import, blocks external calls without explicit consent, labels heuristic scores honestly as non-AI, and verifies all workflows with an automated **pytest** suite (24 tests) and clean Vite production builds.

---

## Two-Minute Project Explanation (Viva / Interview Script)

> "Good morning/afternoon. My final-year B.Tech major project is **EvidenceQA — Retrieval-Augmented Extractive Question Answering with Evidence-Based Hallucination Detection**.
>
> The motivation is simple: modern generative AI tools often sound confident while hallucinating facts that aren't in your source document, and running large models locally needs expensive GPUs or paid APIs. EvidenceQA solves both problems with a transparent, lightweight, three-stage pipeline that runs smoothly on a standard Windows laptop.
>
> **Stage 1 — Document Ingestion & Retrieval:** Users register securely with `bcrypt`-hashed passwords and JWT tokens, then upload PDF, DOCX, TXT, or pasted text. The backend cleans the text, detects scanned image-only PDFs, and segments documents into page-tracked passages stored across 10 normalized SQLite tables. Two independent lexical retrievers — TF-IDF with cosine similarity and Okapi BM25 (`k1 = 1.5, b = 0.75`) — rank the top 10 relevant passages locally in milliseconds.
>
> **Stage 2 — Extractive Answer Selection:** In Lightweight Mode, a CPU-friendly heuristic ranker combines TF-IDF, normalized BM25, and question keyword coverage to highlight the most relevant original sentence — clearly labeled as non-AI. For real neural extraction, users can export the question and retrieved passages as JSON, run a single Google Colab cell using our loaded **BERT-large SQuAD** model, and import the results back. The backend validates that every extracted answer actually appears inside its source passage before saving it to SQLite and tagging it as **Colab Batch Mode**.
>
> **Stage 3 — Hallucination Detection & Research Analytics:** Each question-answer pair is converted into a declarative factual claim and checked against its supporting passage using **DeBERTa-v3 trained on MNLI**, classifying it as `SUPPORTED`, `CONTRADICTED`, or `INSUFFICIENT EVIDENCE` with real probabilities. On our preliminary Colab benchmarks, BM25 achieved **89.66% MRR** on SQuAD v1.1 (`n=200`), BERT QA reached **91.00% F1** on gold context and **78.13% F1** on BM25-retrieved context, and DeBERTa MNLI achieved **90.00% accuracy** (`n=300`, clearly noted as MNLI `validation_matched` rather than FEVER). Everything is visualized as percentages with heatmaps, comparison charts, PDF/CSV/JSON exports, and verified by an automated pytest suite. Thank you!"
