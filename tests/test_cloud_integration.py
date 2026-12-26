"""
Cloud AI integration tests.
Clearly SEPARATED between:
  1) Mocked unit tests (verify consent gating, graceful offline fallback, threshold logic)
  2) Live Colab tests (skipped unless EVIDENCEQA_LIVE_COLAB_URL is set)
"""
import os
from unittest.mock import patch

import pytest

from app.services.cloud_client import CloudAIError, apply_nli_thresholds
from conftest import register_and_login


def test_mocked_cloud_consent_required_blocks_external_call(client):
    h, _ = register_and_login(client, "consent@example.com")
    client.post(
        "/api/documents/text",
        headers=h,
        json={"title": "Secret", "text": "Confidential internal architecture note about token rotation."},
    )

    # Attempting to enable cloud mode without consent must fail with 400
    bad = client.put("/api/settings", headers=h, json={"operating_mode": "cloud"})
    assert bad.status_code == 400

    # Asking with use_cloud_ai=True while consent=False must NOT invoke remote QA
    with patch("app.routers.qa.call_remote_qa") as mock_qa:
        res = client.post(
            "/api/qa/ask",
            headers=h,
            json={"question": "What is this note about?", "use_cloud_ai": True},
        )
        assert res.status_code == 200
        assert res.json()["cloud_status"] == "consent_required"
        mock_qa.assert_not_called()


def test_mocked_cloud_connection_failure_falls_back_honestly(client):
    h, _ = register_and_login(client, "fallback@example.com")
    client.post(
        "/api/documents/text",
        headers=h,
        json={"title": "Paper", "text": "BERT was published in 2018 by researchers at Google AI Language."},
    )
    client.put(
        "/api/settings",
        headers=h,
        json={
            "cloud_ai_consent": True,
            "operating_mode": "cloud",
            "cloud_base_url": "https://offline-colab-example.invalid",
            "cloud_api_key": "dummy-secret",
        },
    )

    with patch("app.routers.qa.call_remote_qa", side_effect=CloudAIError("Connection refused")):
        res = client.post(
            "/api/qa/ask",
            headers=h,
            json={"question": "When was BERT published?", "retriever": "bm25", "use_cloud_ai": True},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["cloud_status"] == "disconnected"
        assert body["mode_used"] == "lightweight"
        assert body["best_answer"] is None
        assert body["verification"] is None
        assert len(body["retrieved_bm25"]) == 1


def test_mocked_cloud_qa_and_nli_pipeline_happy_path(client):
    h, _ = register_and_login(client, "mockok@example.com")
    doc_res = client.post(
        "/api/documents/text",
        headers=h,
        json={"title": "BERT Paper", "text": "BERT was introduced in 2018 by Google AI Language."},
    )
    pid = client.get(f"/api/documents/{doc_res.json()['id']}", headers=h).json()["passages"][0]["id"]

    client.put(
        "/api/settings",
        headers=h,
        json={
            "cloud_ai_consent": True,
            "operating_mode": "cloud",
            "cloud_base_url": "https://mocked-colab.local",
            "cloud_api_key": "mock-key",
        },
    )

    fake_qa = {
        "model_name": "mock-bert-squad",
        "candidates": [{"passage_id": pid, "answer": "2018", "start": 23, "end": 27, "score": 0.9421}],
    }
    fake_nli = {
        "model_name": "mock-deberta-mnli",
        "results": [{"passage_id": pid, "entailment": 0.91, "contradiction": 0.02, "neutral": 0.07}],
    }

    with patch("app.routers.qa.call_remote_qa", return_value=fake_qa), patch(
        "app.routers.qa.call_remote_nli", return_value=fake_nli
    ):
        res = client.post(
            "/api/qa/ask",
            headers=h,
            json={"question": "When was BERT introduced?", "use_cloud_ai": True},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["cloud_status"] == "connected"
        assert body["best_answer"]["answer_text"] == "2018"
        assert body["best_answer"]["model_confidence"] == 0.9421
        assert body["verification"]["label"] == "SUPPORTED"


def test_nli_threshold_decision_logic():
    lbl, _ = apply_nli_thresholds(0.85, 0.05, 0.10, 0.60, 0.60, 0.10)
    assert lbl == "SUPPORTED"
    lbl2, _ = apply_nli_thresholds(0.08, 0.80, 0.12, 0.60, 0.60, 0.10)
    assert lbl2 == "CONTRADICTED"
    lbl3, _ = apply_nli_thresholds(0.55, 0.50, 0.10, 0.60, 0.60, 0.10)
    assert lbl3 == "INSUFFICIENT_EVIDENCE"


@pytest.mark.skipif(
    not os.environ.get("EVIDENCEQA_LIVE_COLAB_URL"),
    reason="Live Google Colab inference test skipped (set EVIDENCEQA_LIVE_COLAB_URL to run against real models).",
)
def test_live_colab_health():
    from app.services.cloud_client import CloudConfig, check_cloud_health

    cfg = CloudConfig(
        base_url=os.environ["EVIDENCEQA_LIVE_COLAB_URL"].rstrip("/"),
        api_key=os.environ.get("EVIDENCEQA_LIVE_COLAB_KEY", ""),
        timeout_seconds=15.0,
    )
    health = check_cloud_health(cfg)
    assert health["reachable"] is True
