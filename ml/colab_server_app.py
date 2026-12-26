"""
FastAPI remote inference server intended to run inside Google Colab.
Exposes:
  - GET  /health
  - POST /qa/extract
  - POST /nli/verify
Protected by X-API-Key header.
"""
import os
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

API_KEY = os.environ.get("EVIDENCEQA_CLOUD_API_KEY", "")
QA_MODEL_NAME = os.environ.get(
    "EVIDENCEQA_QA_MODEL", "bert-large-uncased-whole-word-masking-finetuned-squad"
)
NLI_MODEL_NAME = os.environ.get(
    "EVIDENCEQA_NLI_MODEL", "cross-encoder/nli-deberta-v3-base"
)

app = FastAPI(title="EvidenceQA Colab Inference Server", version="1.0.0")

# Loaded lazily or at startup in Colab
qa_model = None
nli_model = None


def verify_key(x_api_key: str | None) -> None:
    if API_KEY and x_api_key != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key header.")


class QAExtractRequest(BaseModel):
    question: str
    passages: list[dict[str, Any]]


class NLIVerifyRequest(BaseModel):
    claim: str
    evidences: list[dict[str, Any]]
    entailment_threshold: float = 0.60
    contradiction_threshold: float = 0.60
    min_margin: float = 0.10


@app.get("/health")
def health(x_api_key: str | None = Header(default=None)):
    verify_key(x_api_key)
    return {
        "status": "ok",
        "models": {
            "qa_model": QA_MODEL_NAME,
            "qa_loaded": qa_model is not None,
            "nli_model": NLI_MODEL_NAME,
            "nli_loaded": nli_model is not None,
        },
    }


@app.post("/qa/extract")
def qa_extract(payload: QAExtractRequest, x_api_key: str | None = Header(default=None)):
    verify_key(x_api_key)
    if qa_model is None:
        raise HTTPException(status_code=503, detail="QA model not loaded yet.")
    return qa_model.extract_from_passages(payload.question, payload.passages)


@app.post("/nli/verify")
def nli_verify(payload: NLIVerifyRequest, x_api_key: str | None = Header(default=None)):
    verify_key(x_api_key)
    if nli_model is None:
        raise HTTPException(status_code=503, detail="NLI model not loaded yet.")
    return nli_model.verify_against_evidences(
        claim=payload.claim,
        evidences=payload.evidences,
        entailment_threshold=payload.entailment_threshold,
        contradiction_threshold=payload.contradiction_threshold,
        min_margin=payload.min_margin,
    )
