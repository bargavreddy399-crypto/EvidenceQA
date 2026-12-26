# EvidenceQA — Project Report Content

## Project Title
**Retrieval-Augmented Extractive Question Answering with Evidence-Based Hallucination Detection**

---

## Abstract
Large Language Models (LLMs) and modern question-answering systems often generate fluent answers that are factually unsupported by source documents—a phenomenon known as *hallucination*. Additionally, deploying large neural networks locally requires expensive GPU hardware or paid cloud APIs, creating barriers for students and small institutions. This project presents **EvidenceQA**, a lightweight, full-stack, dual-mode Retrieval-Augmented Extractive Question Answering system with evidence-based hallucination detection. Users securely upload PDF, DOCX, TXT, or pasted text documents, which are preprocessed and segmented into passages. Two independent lexical retrieval engines—**TF-IDF with cosine similarity** and **Okapi BM25 (`k1 = 1.5, b = 0.75`)**—rank relevant passages entirely on a standard CPU laptop. In opt-in **Cloud AI Mode**, retrieved passages are sent (only after explicit user privacy consent) to a Google Colab GPU server running a **SQuAD-fine-tuned BERT extractive QA model** to extract exact answer spans with real model confidence. Each question-answer pair is converted into a declarative factual claim and verified against its supporting passage using a pretrained **MNLI Natural Language Inference model**, classifying results as `SUPPORTED`, `CONTRADICTED`, or `INSUFFICIENT EVIDENCE`. An integrated Research Analytics module imports genuine experimental metrics exported from Colab notebooks on SQuAD v1.1 and FEVER/MNLI benchmarks, ensuring zero fabricated results.

---

## Problem Statement
1. **Hallucinations:** Generative QA systems can fabricate dates, names, and numbers not present in the source document.
2. **Lack of Evidence Traceability:** Users cannot easily inspect which exact document, page, and span supported a given answer.
3. **High Hardware & Cost Barriers:** Running PyTorch/Transformers or paying for LLM APIs is impractical for many B.Tech students on integrated-GPU laptops.
4. **Silent Privacy Leaks:** Many tools send private PDFs to third-party APIs without clear user consent.

---

## Existing System vs Proposed System

| Dimension | Existing / Typical System | Proposed System (EvidenceQA) |
|-----------|---------------------------|------------------------------|
| Answer Generation | Free-form generative text (risk of hallucination) | Extractive exact span directly from retrieved source text |
| Verification | Rarely checks answers against evidence | Dedicated MNLI NLI verifier (`SUPPORTED` / `CONTRADICTED` / `INSUFFICIENT EVIDENCE`) |
| Retrieval Transparency | Single black-box vector store | Independent TF-IDF & Okapi BM25 side-by-side comparison with latency & overlap |
| Score Honesty | Often mislabels similarity as "% confidence" | Clearly separates lexical similarity scores from transformer model confidence |
| Resource Usage | Requires GPU, Docker, or paid API keys | Lightweight local mode (i5 CPU, 16 GB RAM) + free Google Colab GPU for heavy AI |
| Privacy | Often auto-uploads docs externally | Explicit consent checkbox required before any external Cloud AI request |

---

## Preliminary Experimental Results (Actual Colab Runs)

All metrics below were generated in Google Colab using `notebooks/EvidenceQA_Research_Evaluation.ipynb` and imported into EvidenceQA's Research Analytics module. No values are fabricated.

### Retrieval (SQuAD v1.1, `n = 200`, 192 unique passages)
| Metric | TF-IDF | Okapi BM25 (`k1=1.5, b=0.75`) |
|--------|--------|-------------------------------|
| Precision@1 | 81.50% | **85.00%** |
| Recall@1 | 81.50% | **85.00%** |
| Precision@5 | 19.00% | **19.10%** |
| Recall@5 | 95.00% | **95.50%** |
| Precision@10 | **9.80%** | 9.75% |
| Recall@10 | **98.00%** | 97.50% |
| MRR | 88.03% | **89.66%** |

### Extractive QA (SQuAD v1.1, `n = 200`, `bert-large-uncased-whole-word-masking-finetuned-squad`)
| Context Setting | Exact Match | F1 Score |
|-----------------|-------------|----------|
| Gold Context | **84.50%** | **91.00%** |
| Retrieved Context (BM25 Top-1) | 72.00% | 78.13% |

### NLI Verification (MNLI `validation_matched`, `n = 300`, `cross-encoder/nli-deberta-v3-base`)
> **Dataset Distinction:** These verification scores are measured on **MNLI `validation_matched`** mapped to EvidenceQA's 3-label schema (`SUPPORTED`, `CONTRADICTED`, `INSUFFICIENT_EVIDENCE`) with thresholds `entailment >= 0.60`, `contradiction >= 0.60`, `margin >= 0.10`. They are **not** actual FEVER benchmark results.

- **Accuracy:** `90.00%` | **Macro Precision:** `90.37%` | **Macro Recall:** `90.17%` | **Macro F1:** `89.96%`
- **Confusion Matrix (Rows = True, Cols = Pred):** `SUPPORTED [88, 2, 16]`, `CONTRADICTED [1, 96, 3]`, `INSUFFICIENT_EVIDENCE [1, 7, 86]`

---

## Advantages
- Exact source-grounded answers with highlighted text spans and document/page citations.
- Real hallucination detection with transparent entailment/contradiction/neutral probabilities.
- Zero local PyTorch/TensorFlow bloat; fast startup on Windows 11 laptops.
- Secure authentication (`bcrypt` + JWT) with strict per-user data isolation.
- Honest offline fallback when Colab disconnects — never fabricates results.
- Full reproducible research evaluation notebooks with CSV/JSON exports.

## Limitations
- Lexical retrieval (TF-IDF/BM25) struggles with synonyms and paraphrasing compared to dense semantic embeddings.
- Scanned image-only PDFs require OCR before upload (EvidenceQA detects and reports them clearly).
- Free Google Colab sessions expire after inactivity and require restarting the tunnel cell.
- Rule-based claim construction works best on standard WH-questions; very complex multi-clause questions may produce awkward phrasing.

## Future Enhancements
- Optional hybrid retrieval combining BM25 with lightweight dense embeddings (e.g., Reciprocal Rank Fusion).
- Built-in OCR integration (Tesseract) for scanned PDFs.
- Multi-hop / multi-document cross-passage reasoning and verification.
- LLM-assisted (or T5-based) claim normalization evaluated on QA-NLI datasets.
- Persistent self-hosted GPU deployment with Docker/Kubernetes for institutional use.
- Fine-tuning threshold calibration automatically via validation-set ROC/PR curves.
