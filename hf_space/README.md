---
title: EvidenceQA Inference Server
emoji: 🔍
colorFrom: navy
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# EvidenceQA — Hugging Face Spaces CPU Inference Server

Standalone FastAPI inference server for **EvidenceQA**, designed to run on **free Hugging Face Spaces CPU hardware** (2 vCPU, 16 GB RAM).

## Pretrained Models
- **Extractive QA:** `distilbert-base-cased-distilled-squad` (compact SQuAD-fine-tuned DistilBERT)
- **Evidence Verification (NLI):** `cross-encoder/nli-MiniLM2-L6-H768` (compact MNLI cross-encoder returning `entailment`, `contradiction`, and `neutral` probabilities)

Both models can be overridden with Space environment variables:
- `EVIDENCEQA_QA_MODEL`
- `EVIDENCEQA_NLI_MODEL`
- `EVIDENCEQA_PRELOAD_MODELS` (`true` or `false`)

## Endpoints
- `GET /` — Service overview
- `GET /health` — Readiness & loaded model metadata
- `POST /qa/extract` — Extract best answer spans from top retrieved passages
- `POST /nli/verify` — Classify `(evidence, claim)` pairs into `SUPPORTED`, `CONTRADICTED`, or `INSUFFICIENT_EVIDENCE`

## Manual Deployment Steps (Account Required)
1. Create a free account at [huggingface.co](https://huggingface.co/).
2. Create a new **Space**:
   - **SDK:** Docker (Blank)
   - **Hardware:** CPU basic (Free)
   - **Visibility:** Public or Private (recommended: Private if using personal docs; note private Spaces require an HF token or keep a strong `EVIDENCEQA_API_KEY` secret).
3. Upload the files inside this `hf_space/` folder (`app.py`, `requirements.txt`, `Dockerfile`, `README.md`) to the Space repository.
4. In the Space's **Settings → Variables and secrets**, add a **Secret**:
   - Name: `EVIDENCEQA_API_KEY`
   - Value: a strong random string (generate locally with `python -c "import secrets; print(secrets.token_urlsafe(32))"`)
5. Wait for the Docker build to finish and status to turn **Running**.
6. Copy the Space's direct URL (`https://<username>-<space-name>.hf.space`).
7. In your local **EvidenceQA → Settings**:
   - Check **Explicit Privacy Consent**.
   - Select **Cloud AI Mode**.
   - Paste the Space URL and your `EVIDENCEQA_API_KEY`.
   - Click **Save Settings** and **Test Connection**.
   > First request after sleep may take ~20–40 seconds while Hugging Face Spaces wakes up and loads the models.

## Academic Note
For full-scale **BERT-large SQuAD v1.1** and **DeBERTa-v3 MNLI/FEVER** research benchmarks, use the existing GPU notebooks in `../notebooks/`.
