"""EvidenceQA — Hugging Face Spaces CPU Inference Server.

Deployable standalone FastAPI service using compact pretrained models suitable
for free Hugging Face Spaces CPU hardware:
  - Extractive QA: distilbert-base-cased-distilled-squad
  - NLI Verification: cross-encoder/nli-MiniLM2-L6-H768

Endpoints (matches EvidenceQA local backend contract):
  - GET  /
  - GET  /health
  - POST /qa/extract
  - POST /nli/verify

Security:
  Set the `EVIDENCEQA_API_KEY` Space Secret to require an `X-API-Key` header
  on all inference endpoints. Never commit API keys to this repository.
"""
from contextlib import asynccontextmanager
import logging
import os
import secrets
import time
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("evidenceqa.hf_space")

QA_MODEL_NAME = os.environ.get(
    "EVIDENCEQA_QA_MODEL",
    "distilbert-base-cased-distilled-squad",
)
NLI_MODEL_NAME = os.environ.get(
    "EVIDENCEQA_NLI_MODEL",
    "cross-encoder/nli-MiniLM2-L6-H768",
)
API_KEY = os.environ.get("EVIDENCEQA_API_KEY", "").strip()
PRELOAD_MODELS = os.environ.get("EVIDENCEQA_PRELOAD_MODELS", "true").lower() == "true"

# Runtime state (populated lazily or during startup)
_state: dict[str, Any] = {
    "started_at": time.time(),
    "qa_pipeline": None,
    "qa_error": None,
    "nli_tokenizer": None,
    "nli_model": None,
    "nli_id2label": {},
    "nli_error": None,
    "device": "cpu",
}


def _verify_api_key(x_api_key: str | None) -> None:
    """Validate optional API key using constant-time comparison."""
    if not API_KEY:
        return
    if not x_api_key or not secrets.compare_digest(x_api_key.strip(), API_KEY):
        raise HTTPException(
            status_code=401,
            detail="Invalid or missing X-API-Key header.",
        )


def _load_qa_model() -> None:
    if _state["qa_pipeline"] is not None:
        return
    try:
        import torch
        from transformers import pipeline

        device_idx = 0 if torch.cuda.is_available() else -1
        _state["device"] = "cuda" if torch.cuda.is_available() else "cpu"
        logger.info("Loading QA model '%s' on %s...", QA_MODEL_NAME, _state["device"])
        _state["qa_pipeline"] = pipeline(
            "question-answering",
            model=QA_MODEL_NAME,
            tokenizer=QA_MODEL_NAME,
            device=device_idx,
        )
        _state["qa_error"] = None
        logger.info("QA model loaded successfully.")
    except Exception as exc:
        _state["qa_error"] = str(exc)
        logger.exception("Failed to load QA model '%s'", QA_MODEL_NAME)


def _load_nli_model() -> None:
    if _state["nli_model"] is not None:
        return
    try:
        import torch
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        device_str = "cuda" if torch.cuda.is_available() else "cpu"
        _state["device"] = device_str
        logger.info("Loading NLI model '%s' on %s...", NLI_MODEL_NAME, device_str)
        tokenizer = AutoTokenizer.from_pretrained(NLI_MODEL_NAME)
        model = AutoModelForSequenceClassification.from_pretrained(NLI_MODEL_NAME).to(device_str)
        model.eval()
        id2label = {int(k): str(v).lower() for k, v in model.config.id2label.items()}
        _state["nli_tokenizer"] = tokenizer
        _state["nli_model"] = model
        _state["nli_id2label"] = id2label
        _state["nli_error"] = None
        logger.info("NLI model loaded successfully (labels=%s).", id2label)
    except Exception as exc:
        _state["nli_error"] = str(exc)
        logger.exception("Failed to load NLI model '%s'", NLI_MODEL_NAME)


def _score_nli_pair(evidence: str, claim: str) -> dict[str, float]:
    import torch

    tokenizer = _state["nli_tokenizer"]
    model = _state["nli_model"]
    id2label = _state["nli_id2label"]
    device_str = _state["device"]

    inputs = tokenizer(
        evidence,
        claim,
        return_tensors="pt",
        truncation=True,
        max_length=512,
    ).to(device_str)
    with torch.no_grad():
        logits = model(**inputs).logits
        probs = torch.softmax(logits, dim=-1).squeeze(0).cpu().tolist()

    out = {"entailment": 0.0, "contradiction": 0.0, "neutral": 0.0}
    for idx, p in enumerate(probs):
        lbl = id2label.get(idx, "")
        if "entail" in lbl:
            out["entailment"] = float(p)
        elif "contradict" in lbl:
            out["contradiction"] = float(p)
        else:
            out["neutral"] = float(p)
    return out


def _decide_label(
    probs: dict[str, float],
    entailment_threshold: float,
    contradiction_threshold: float,
    min_margin: float,
) -> str:
    ent = probs["entailment"]
    con = probs["contradiction"]
    if ent >= entailment_threshold and (ent - con) >= min_margin:
        return "SUPPORTED"
    if con >= contradiction_threshold and (con - ent) >= min_margin:
        return "CONTRADICTED"
    return "INSUFFICIENT_EVIDENCE"


@asynccontextmanager
async def lifespan(app: FastAPI):
    if PRELOAD_MODELS:
        _load_qa_model()
        _load_nli_model()
    yield


app = FastAPI(
    title="EvidenceQA Inference Server (Hugging Face Spaces)",
    description=(
        "CPU-friendly extractive QA (DistilBERT SQuAD) and NLI evidence verification "
        "(MiniLM MNLI) API compatible with the EvidenceQA local backend."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# EvidenceQA calls this server-to-server from FastAPI; keep CORS permissive only for health checks if needed.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "X-API-Key"],
)


# ---------------------------------------------------------------------------
# Request Schemas
# ---------------------------------------------------------------------------
class PassagePayload(BaseModel):
    passage_id: int | str | None = None
    text: str = Field(..., min_length=1)
    document_title: str = ""
    page_number: int | None = None


class QAExtractRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    passages: list[PassagePayload] = Field(..., min_length=1, max_length=10)


class NLIVerifyRequest(BaseModel):
    claim: str = Field(..., min_length=2, max_length=1000)
    evidences: list[PassagePayload] = Field(..., min_length=1, max_length=10)
    entailment_threshold: float = Field(default=0.60, ge=0.1, le=0.99)
    contradiction_threshold: float = Field(default=0.60, ge=0.1, le=0.99)
    min_margin: float = Field(default=0.10, ge=0.0, le=0.5)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------
@app.get("/")
def root():
    return {
        "service": "EvidenceQA Inference Server",
        "version": "1.0.0",
        "auth_required": bool(API_KEY),
        "endpoints": {
            "health": "GET /health",
            "qa_extract": "POST /qa/extract",
            "nli_verify": "POST /nli/verify",
            "docs": "GET /docs",
        },
        "models": {
            "qa_model": QA_MODEL_NAME,
            "nli_model": NLI_MODEL_NAME,
        },
    }


@app.get("/health")
def health(x_api_key: str | None = Header(default=None)):
    _verify_api_key(x_api_key)
    qa_loaded = _state["qa_pipeline"] is not None
    nli_loaded = _state["nli_model"] is not None
    return {
        "status": "ok" if (qa_loaded and nli_loaded) else "degraded",
        "uptime_seconds": round(time.time() - _state["started_at"], 1),
        "device": _state["device"],
        "auth_enabled": bool(API_KEY),
        "models": {
            "qa_model": QA_MODEL_NAME,
            "qa_loaded": qa_loaded,
            "qa_error": _state["qa_error"],
            "nli_model": NLI_MODEL_NAME,
            "nli_loaded": nli_loaded,
            "nli_error": _state["nli_error"],
        },
    }


@app.post("/qa/extract")
def qa_extract(payload: QAExtractRequest, x_api_key: str | None = Header(default=None)):
    _verify_api_key(x_api_key)
    _load_qa_model()
    qa_pipe = _state["qa_pipeline"]
    if qa_pipe is None:
        raise HTTPException(
            status_code=503,
            detail=f"QA model is unavailable: {_state['qa_error'] or 'not loaded'}",
        )

    start = time.perf_counter()
    candidates: list[dict[str, Any]] = []
    for p in payload.passages:
        context = p.text.strip()
        if not context:
            continue
        try:
            out = qa_pipe(
                question=payload.question,
                context=context,
                handle_impossible_answer=False,
            )
            candidates.append(
                {
                    "passage_id": p.passage_id,
                    "document_title": p.document_title,
                    "page_number": p.page_number,
                    "answer": str(out["answer"]),
                    "start": int(out["start"]),
                    "end": int(out["end"]),
                    "score": round(float(out["score"]), 6),
                }
            )
        except Exception as exc:
            logger.warning("QA extraction failed on passage %s: %s", p.passage_id, exc)

    candidates.sort(key=lambda c: c["score"], reverse=True)
    return {
        "model_name": QA_MODEL_NAME,
        "latency_ms": round((time.perf_counter() - start) * 1000, 1),
        "best": candidates[0] if candidates else None,
        "candidates": candidates,
    }


@app.post("/nli/verify")
def nli_verify(payload: NLIVerifyRequest, x_api_key: str | None = Header(default=None)):
    _verify_api_key(x_api_key)
    _load_nli_model()
    if _state["nli_model"] is None or _state["nli_tokenizer"] is None:
        raise HTTPException(
            status_code=503,
            detail=f"NLI model is unavailable: {_state['nli_error'] or 'not loaded'}",
        )

    start = time.perf_counter()
    results: list[dict[str, Any]] = []
    for ev in payload.evidences:
        text = ev.text.strip()
        if not text:
            continue
        probs = _score_nli_pair(text, payload.claim)
        label = _decide_label(
            probs,
            payload.entailment_threshold,
            payload.contradiction_threshold,
            payload.min_margin,
        )
        results.append(
            {
                "passage_id": ev.passage_id,
                "document_title": ev.document_title,
                "page_number": ev.page_number,
                "entailment": round(probs["entailment"], 6),
                "contradiction": round(probs["contradiction"], 6),
                "neutral": round(probs["neutral"], 6),
                "label": label,
            }
        )

    return {
        "model_name": NLI_MODEL_NAME,
        "latency_ms": round((time.perf_counter() - start) * 1000, 1),
        "results": results,
    }
