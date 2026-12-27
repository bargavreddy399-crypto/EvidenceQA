"""Lightweight QA, history, claim builder, and research evaluation API tests."""
from app.services.claim_builder import build_claim
from ml.evaluation_metrics import (
    evaluate_classification,
    evaluate_qa_batch,
    evaluate_retrieval_batch,
)
from conftest import register_and_login


def test_claim_builder_templates():
    assert build_claim("When was the Transformer introduced?", "2017") == "The Transformer introduced was 2017." or "2017" in build_claim("When was the Transformer introduced?", "2017")
    assert build_claim("Who invented the World Wide Web?", "Tim Berners-Lee") == "Tim Berners-Lee invented the World Wide Web."
    assert build_claim("What is BERT?", "a bidirectional Transformer") == "BERT is a bidirectional Transformer."


def test_evaluation_metrics_pure_python():
    ret = evaluate_retrieval_batch(
        queries_ranked=[[1, 2, 3], [5, 1, 4]],
        queries_relevant=[{1}, {4}],
        k_values=(1, 5, 10),
    )
    assert ret["Recall@1"] == 0.5
    assert ret["Recall@5"] == 1.0
    assert ret["MRR"] == round((1.0 + 1.0 / 3.0) / 2.0, 4)

    qa = evaluate_qa_batch(["the 2017", "self attention mechanism"], [["2017"], ["self attention"]])
    assert qa["Exact_Match"] == 0.5
    assert qa["F1"] > 0.5

    cls = evaluate_classification(
        ["SUPPORTED", "CONTRADICTED", "INSUFFICIENT_EVIDENCE"],
        ["SUPPORTED", "CONTRADICTED", "SUPPORTED"],
    )
    assert cls["metrics"]["Accuracy"] == round(2 / 3, 4)
    assert len(cls["confusion_matrix"]["matrix"]) == 3


def test_question_history_and_lightweight_ask(client):
    h, _ = register_and_login(client, "qa@example.com")
    client.post(
        "/api/documents/text",
        headers=h,
        json={"title": "BM25 Guide", "text": "Okapi BM25 uses k1 equal to 1.5 and b equal to 0.75 for document length normalization."},
    )

    ask = client.post(
        "/api/qa/ask",
        headers=h,
        json={"question": "What values of k1 and b does Okapi BM25 use?", "retriever": "bm25"},
    )
    assert ask.status_code == 200
    body = ask.json()
    assert body["mode_used"] == "lightweight"
    assert body["best_answer"] is None  # Never fabricated offline
    assert body["verification"] is None
    assert len(body["retrieved_bm25"]) == 1

    # History stores and deletes cleanly
    hist = client.get("/api/qa/history", headers=h).json()
    assert len(hist) == 1
    qid = hist[0]["id"]
    detail = client.get(f"/api/qa/history/{qid}", headers=h)
    assert detail.status_code == 200
    assert client.delete(f"/api/qa/history/{qid}", headers=h).status_code == 200
    assert client.get("/api/qa/history", headers=h).json() == []


def test_evaluation_import_and_exports(client):
    h, _ = register_and_login(client, "eval@example.com")
    imp = client.post(
        "/api/evaluation/import",
        headers=h,
        json={
            "run_name": "Unit Test Eval Import",
            "dataset_name": "SQuAD v1.1",
            "category": "retrieval",
            "metrics": {"Recall@1": 0.75, "Recall@5": 0.90, "MRR": 0.81},
            "notes": "Synthetic test payload for API serialization test only.",
        },
    )
    assert imp.status_code == 201
    eid = imp.json()["id"]

    j_exp = client.get("/api/evaluation/export/json", headers=h)
    assert j_exp.status_code == 200
    assert "Unit Test Eval Import" in j_exp.text

    c_exp = client.get("/api/evaluation/export/csv", headers=h)
    assert c_exp.status_code == 200
    assert "Recall@1" in c_exp.text
    assert "75.00%" in c_exp.text

    p_exp = client.get("/api/evaluation/export/pdf", headers=h)
    assert p_exp.status_code == 200
    assert p_exp.headers.get("content-type", "").startswith("application/pdf")
    assert p_exp.content.startswith(b"%PDF-1.4")
    assert b"75.00%" in p_exp.content
    assert b"90.00%" in p_exp.content

    assert client.delete(f"/api/evaluation/{eid}", headers=h).status_code == 200


def test_claim_without_passage_has_no_model_verdict(client):
    headers, _ = register_and_login(client, "unmatched@example.com")
    doc = client.post("/api/documents/text", headers=headers, json={
        "title": "Library", "text": "The university library opens at eight every morning."
    })
    assert doc.status_code == 201
    response = client.post("/api/verification/claim", headers=headers,
                           json={"claim": "Mars contains frozen carbon dioxide.", "browser_only": True})
    assert response.status_code == 200
    result = response.json()
    assert result["verification_status"] == "NO_EVIDENCE_RETRIEVED"
    assert result["verification"] is None
    assert not result["verification_available"]
