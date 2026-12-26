"""Secure server-side HTTP client for remote AI inference (Hugging Face Spaces or Google Colab)."""
from dataclasses import dataclass
import time
from typing import Any

import httpx

from ..config import get_settings


@dataclass
class CloudConfig:
    base_url: str
    api_key: str
    timeout_seconds: float


class CloudAIError(RuntimeError):
    """Raised when the remote cloud inference server fails or is unreachable."""


def resolve_cloud_config(user_base_url: str = "", user_api_key: str = "") -> CloudConfig:
    """Resolve effective cloud config from user settings falling back to server env vars."""
    settings = get_settings()
    base_url = (user_base_url or settings.cloud_ai_base_url or "").strip().rstrip("/")
    api_key = (user_api_key or settings.cloud_ai_api_key or "").strip()
    return CloudConfig(
        base_url=base_url,
        api_key=api_key,
        timeout_seconds=settings.cloud_ai_timeout_seconds,
    )


def _headers(api_key: str) -> dict[str, str]:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if api_key:
        headers["X-API-Key"] = api_key
    return headers


def check_cloud_health(config: CloudConfig) -> dict[str, Any]:
    """Check whether the remote inference server (HF Spaces / Colab) is reachable and ready."""
    if not config.base_url:
        return {
            "reachable": False,
            "status": "unconfigured",
            "message": "No remote inference server URL (Hugging Face Spaces or Google Colab) is configured.",
            "models": {},
            "latency_ms": None,
        }

    url = f"{config.base_url}/health"
    start = time.perf_counter()
    try:
        with httpx.Client(timeout=min(config.timeout_seconds, 15.0)) as client:
            resp = client.get(url, headers=_headers(config.api_key))
        latency_ms = round((time.perf_counter() - start) * 1000, 1)
        if resp.status_code == 200:
            data = resp.json()
            server_status = data.get("status", "ok")
            if server_status == "degraded":
                return {
                    "reachable": True,
                    "status": "degraded",
                    "message": "Server is reachable, but one or more AI models are still loading or failed to load.",
                    "models": data.get("models", {}),
                    "latency_ms": latency_ms,
                }
            return {
                "reachable": True,
                "status": "connected",
                "message": "Connected to remote Cloud AI inference server.",
                "models": data.get("models", {}),
                "latency_ms": latency_ms,
            }
        return {
            "reachable": False,
            "status": "disconnected",
            "message": f"Remote server responded with HTTP {resp.status_code}. Check URL and API key.",
            "models": {},
            "latency_ms": latency_ms,
        }
    except httpx.TimeoutException:
        return {
            "reachable": False,
            "status": "disconnected",
            "message": "Connection to remote inference server timed out (if using free HF Spaces, it may still be waking up).",
            "models": {},
            "latency_ms": None,
        }
    except Exception as exc:
        return {
            "reachable": False,
            "status": "disconnected",
            "message": f"Unable to reach remote inference server: {exc}",
            "models": {},
            "latency_ms": None,
        }


def call_remote_qa(
    config: CloudConfig,
    question: str,
    passages: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    Send question + retrieved passages to the remote SQuAD BERT extractive QA endpoint.
    Never called unless user explicitly activated Cloud AI Mode with consent.
    """
    if not config.base_url:
        raise CloudAIError("Cloud AI server URL is not configured.")
    url = f"{config.base_url}/qa/extract"
    payload = {"question": question, "passages": passages}
    try:
        with httpx.Client(timeout=config.timeout_seconds) as client:
            resp = client.post(url, json=payload, headers=_headers(config.api_key))
        if resp.status_code == 401 or resp.status_code == 403:
            raise CloudAIError("Remote Cloud AI rejected API key (unauthorized).")
        if resp.status_code != 200:
            raise CloudAIError(f"Remote QA service returned HTTP {resp.status_code}: {resp.text[:300]}")
        return resp.json()
    except CloudAIError:
        raise
    except Exception as exc:
        raise CloudAIError(f"Failed to reach remote QA service: {exc}") from exc


def call_remote_nli(
    config: CloudConfig,
    claim: str,
    evidence_items: list[dict[str, Any]],
    entailment_threshold: float,
    contradiction_threshold: float,
    min_margin: float,
) -> dict[str, Any]:
    """
    Send factual claim + evidence passages to the remote MNLI verification endpoint.
    """
    if not config.base_url:
        raise CloudAIError("Cloud AI server URL is not configured.")
    url = f"{config.base_url}/nli/verify"
    payload = {
        "claim": claim,
        "evidences": evidence_items,
        "entailment_threshold": entailment_threshold,
        "contradiction_threshold": contradiction_threshold,
        "min_margin": min_margin,
    }
    try:
        with httpx.Client(timeout=config.timeout_seconds) as client:
            resp = client.post(url, json=payload, headers=_headers(config.api_key))
        if resp.status_code == 401 or resp.status_code == 403:
            raise CloudAIError("Remote Cloud AI rejected API key (unauthorized).")
        if resp.status_code != 200:
            raise CloudAIError(f"Remote NLI service returned HTTP {resp.status_code}: {resp.text[:300]}")
        return resp.json()
    except CloudAIError:
        raise
    except Exception as exc:
        raise CloudAIError(f"Failed to reach remote NLI service: {exc}") from exc


def apply_nli_thresholds(
    entailment_prob: float,
    contradiction_prob: float,
    neutral_prob: float,
    entailment_threshold: float,
    contradiction_threshold: float,
    min_margin: float,
) -> tuple[str, str]:
    """
    Apply configurable decision thresholds to NLI probabilities.
    Returns (label, human_readable_explanation).
    """
    if (
        entailment_prob >= entailment_threshold
        and (entailment_prob - contradiction_prob) >= min_margin
    ):
        return (
            "SUPPORTED",
            f"Entailment probability ({entailment_prob:.3f}) met threshold "
            f"({entailment_threshold:.2f}) with margin ≥ {min_margin:.2f} over contradiction ({contradiction_prob:.3f}).",
        )
    if (
        contradiction_prob >= contradiction_threshold
        and (contradiction_prob - entailment_prob) >= min_margin
    ):
        return (
            "CONTRADICTED",
            f"Contradiction probability ({contradiction_prob:.3f}) met threshold "
            f"({contradiction_threshold:.2f}) with margin ≥ {min_margin:.2f} over entailment ({entailment_prob:.3f}).",
        )
    return (
        "INSUFFICIENT_EVIDENCE",
        f"Neither entailment ({entailment_prob:.3f} vs {entailment_threshold:.2f}) "
        f"nor contradiction ({contradiction_prob:.3f} vs {contradiction_threshold:.2f}) "
        f"met the configured threshold and margin ({min_margin:.2f}). Neutral={neutral_prob:.3f}.",
    )
