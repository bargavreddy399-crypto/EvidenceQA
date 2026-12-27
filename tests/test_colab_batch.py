"""Tests for Colab batch AI request export, strict result validation & import, and notebook integrity."""
import ast
import json
from pathlib import Path

from conftest import register_and_login


def _create_question(client, headers, text, question):
    r_doc = client.post("/api/documents/text", headers=headers, json={"title": "Colab Doc", "text": text})
    assert r_doc.status_code == 201
    r_ask = client.post(
        "/api/qa/ask",
        headers=headers,
        json={"question": question, "retriever": "bm25"},
    )
    assert r_ask.status_code == 200
    return r_ask.json()


def test_export_and_import_colab_batch_happy_path_and_history(client):
    h, _ = register_and_login(client, "batch@example.com")
    passage_text = "The Transformer architecture was introduced by Vaswani et al. in 2017 and relies on self-attention."
    asked = _create_question(client, h, passage_text, "When was the Transformer architecture introduced?")
    qid = asked["question_id"]

    # 1. Export request JSON
    exp = client.get(f"/api/qa/history/{qid}/export-ai-request", headers=h)
    assert exp.status_code == 200
    assert f"evidenceqa_ai_request_{qid}.json" in exp.headers.get("content-disposition", "")
    req_json = exp.json()
    assert req_json["schema_version"] == "evidenceqa_ai_batch_v1"
    assert req_json["question_id"] == qid
    assert req_json["question_text"] == asked["question_text"]
    assert len(req_json["passages"]) == 1
    pid = req_json["passages"][0]["passage_id"]

    # 2. Import valid real-format results (simulate Colab output using actual passage_id & substring)
    import_payload = {
        "schema_version": "evidenceqa_ai_batch_v1",
        "question_id": qid,
        "question_text": asked["question_text"],
        "qa_model_name": "bert-large-uncased-whole-word-masking-finetuned-squad",
        "device": "cuda",
        "candidates": [
            {
                "passage_id": pid,
                "answer": "2017",
                "start": 0,  # Intentionally shifted; backend should locate exact offset in source passage
                "end": 4,
                "score": 0.9798,
            }
        ],
        "verification": {
            "passage_id": pid,
            "claim": "The Transformer architecture was introduced in 2017.",
            "entailment": 0.9948,
            "contradiction": 0.0012,
            "neutral": 0.0040,
            "label": "SUPPORTED",
            "model_name": "cross-encoder/nli-deberta-v3-base",
        },
    }
    imp = client.post(f"/api/qa/history/{qid}/import-ai-results", headers=h, json=import_payload)
    assert imp.status_code == 200, imp.text
    body = imp.json()
    assert body["mode_used"] == "cloud"
    assert body["status"] == "completed_colab_batch"
    assert body["cloud_status"] == "colab_batch_imported"
    assert body["extraction_method"] == "transformer_qa"
    assert body["best_answer"]["answer_text"] == "2017"
    assert body["best_answer"]["model_confidence"] == 0.9798
    assert passage_text[body["best_answer"]["start_char"] : body["best_answer"]["end_char"]] == "2017"
    assert body["verification_available"] is True
    assert body["verification_status"] == "SUPPORTED"
    assert body["verification"]["entailment_prob"] == 0.9948

    # 3. Persisted in SQLite Question History list & detail
    hist_list = client.get("/api/qa/history", headers=h).json()
    assert len(hist_list) == 1
    assert hist_list[0]["best_answer_text"] == "2017"
    assert hist_list[0]["verification_label"] == "SUPPORTED"

    # Re-importing replaces rows cleanly instead of duplicating
    imp2 = client.post(f"/api/qa/history/{qid}/import-ai-results", headers=h, json=import_payload)
    assert imp2.status_code == 200
    assert len(imp2.json()["candidate_answers"]) == 1


def test_import_validation_rejects_mismatched_and_fabricated_payloads(client):
    h1, _ = register_and_login(client, "owner@example.com")
    h2, _ = register_and_login(client, "other@example.com")
    asked = _create_question(
        client,
        h1,
        "Okapi BM25 uses k1 equal to 1.5 and b equal to 0.75 for document ranking.",
        "What value of b does Okapi BM25 use?",
    )
    qid = asked["question_id"]
    pid = client.get(f"/api/qa/history/{qid}/export-ai-request", headers=h1).json()["passages"][0]["passage_id"]

    # User isolation
    assert client.get(f"/api/qa/history/{qid}/export-ai-request", headers=h2).status_code == 404

    base_ok = {
        "schema_version": "evidenceqa_ai_batch_v1",
        "question_id": qid,
        "question_text": asked["question_text"],
        "candidates": [{"passage_id": pid, "answer": "0.75", "start": 0, "end": 4, "score": 0.95}],
    }

    # Wrong schema_version
    bad_schema = {**base_ok, "schema_version": "wrong_v99"}
    assert client.post(f"/api/qa/history/{qid}/import-ai-results", headers=h1, json=bad_schema).status_code == 400

    # Wrong question_id
    bad_id = {**base_ok, "question_id": qid + 99}
    assert client.post(f"/api/qa/history/{qid}/import-ai-results", headers=h1, json=bad_id).status_code == 400

    # Wrong question_text
    bad_q = {**base_ok, "question_text": "Completely different question?"}
    assert client.post(f"/api/qa/history/{qid}/import-ai-results", headers=h1, json=bad_q).status_code == 400

    # Unknown passage_id
    bad_pid = {**base_ok, "candidates": [{"passage_id": 999999, "answer": "0.75", "start": 0, "end": 4, "score": 0.95}]}
    assert client.post(f"/api/qa/history/{qid}/import-ai-results", headers=h1, json=bad_pid).status_code == 400

    # Fabricated answer not present in source passage
    bad_ans = {**base_ok, "candidates": [{"passage_id": pid, "answer": "invented answer 1999", "start": 0, "end": 20, "score": 0.99}]}
    assert client.post(f"/api/qa/history/{qid}/import-ai-results", headers=h1, json=bad_ans).status_code == 400

    # Invalid NLI probability sum
    bad_nli = {
        **base_ok,
        "verification": {
            "passage_id": pid,
            "claim": "Okapi BM25 uses b equal to 0.75.",
            "entailment": 0.80,
            "contradiction": 0.80,
            "neutral": 0.20,
            "label": "SUPPORTED",
        },
    }
    assert client.post(f"/api/qa/history/{qid}/import-ai-results", headers=h1, json=bad_nli).status_code == 400


def test_colab_notebook_batch_cell_is_valid_json_and_python():
    nb_path = Path(__file__).resolve().parents[1] / "notebooks" / "EvidenceQA_Colab_Inference_Server.ipynb"
    nb = json.loads(nb_path.read_text(encoding="utf-8"))
    assert len(nb["cells"]) >= 9
    batch_cell = nb["cells"][-1]
    assert batch_cell["cell_type"] == "code"
    src = "".join(batch_cell["source"])
    ast.parse(src)
    assert "evidenceqa_ai_batch_v1" in src
    assert "files.upload()" in src
    assert "files.download(" in src


def test_browser_ai_history_and_claim(client):
    h, _ = register_and_login(client, "browser@example.com")
    text = "The campus library opens at eight on weekdays."
    asked = _create_question(client, h, text, "When does the campus library open?")
    pid = asked["retrieved_bm25"][0]["passage_id"]
    url = f"/api/qa/history/{asked['question_id']}"
    scores = dict(passage_id=pid, entailment=.95, contradiction=.02, neutral=.03)
    body = dict(schema_version="evidenceqa_browser_v1", question_id=asked["question_id"],
                question_text=asked["question_text"], candidates=[dict(passage_id=pid, answer="eight", score=.8)],
                verification=dict(scores, claim=text))
    assert client.post(url+"/import-ai-results", headers=h, json=body).status_code == 200
    saved = client.get(url, headers=h).json()
    assert saved["mode_used"] == "browser"
    assert saved["best_answer"]["answer_text"] == "eight"
    assert saved["verification"]["label"] == "SUPPORTED"
    assert client.post(url+"/import-ai-results", headers=h, json=body).status_code == 409
    path = "/api/verification/claim"
    request = dict(claim=text, browser_only=True)
    assert client.post(path, headers=h, json=request).json()["status"] == "browser_pending"
    request["browser_scores"] = dict(scores, passage_id=pid+1)
    assert client.post(path, headers=h, json=request).status_code == 409
    request["browser_scores"] = scores
    result = client.post(path, headers=h, json=request).json()
    assert result["cloud_status"] == "browser"
    assert result["verification"]["label"] == "SUPPORTED"
