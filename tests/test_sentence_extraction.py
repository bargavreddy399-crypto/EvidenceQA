"""Tests for lightweight heuristic sentence extraction, honest verification status,
missing evidence, unrelated questions, cloud fallback, and HF Space server contract.
"""
import ast
from pathlib import Path
from unittest.mock import patch

from app.services.cloud_client import CloudAIError
from app.services.retrieval import PassageRecord
from app.services.sentence_extractor import extract_top_sentences, segment_sentences
from conftest import register_and_login


def test_sentence_segmentation_preserves_offsets_and_abbreviations():
    text = (
        "Dr. Smith proposed Okapi BM25 with k1 equal to 1.5 and b equal to 0.75. "
        "It improves ranking over long documents! Does it require a GPU?"
    )
    spans = segment_sentences(text)
    assert len(spans) == 3
    for s_text, c_start, c_end in spans:
        assert text[c_start:c_end] == s_text
    assert "Dr. Smith" in spans[0][0]
    assert "1.5" in spans[0][0]
    assert "0.75" in spans[0][0]


def test_heuristic_sentence_extractor_ranks_best_sentence_and_rejects_unrelated():
    p1 = PassageRecord(
        passage_id=10,
        document_id=1,
        document_title="NLP Notes",
        original_filename="notes.txt",
        page_number=2,
        passage_index=0,
        text=(
            "Many early NLP pipelines relied on manual rules and regular expressions. "
            "The Transformer architecture introduced by Vaswani et al. in 2017 uses multi-head self-attention without recurrence. "
            "Databases store structured records efficiently using indexes."
        ),
        word_count=37,
    )

    best, cands, elapsed_ms = extract_top_sentences(
        "When was the Transformer architecture introduced and what does it use?",
        [p1],
        top_n=3,
    )
    assert best is not None
    assert "2017" in best.answer_text
    assert "self-attention" in best.answer_text
    assert p1.text[best.char_start : best.char_end] == best.answer_text
    assert best.page_number == 2
    assert best.keyword_coverage > 0.5
    assert best.tfidf_score > 0.0
    assert best.bm25_score > 0.0
    assert "NOT transformer-based AI" in best.disclaimer
    assert elapsed_ms >= 0.0
    assert len(cands) >= 1

    # Unrelated question must NOT fabricate an extracted sentence
    none_best, none_cands, _ = extract_top_sentences(
        "How do you bake a sourdough loaf with cinnamon?",
        [p1],
    )
    assert none_best is None
    assert none_cands == []

    # Empty passages return None safely
    e_best, e_cands, _ = extract_top_sentences("What is BERT?", [])
    assert e_best is None
    assert e_cands == []


def test_ask_lightweight_returns_heuristic_answer_and_unavailable_verification(client):
    h, _ = register_and_login(client, "heur@example.com")
    client.post(
        "/api/documents/text",
        headers=h,
        json={
            "title": "Retrieval Guide",
            "text": (
                "Preprocessing removes English stop words and lowercases text. "
                "Okapi BM25 sets k1 equal to 1.5 and b equal to 0.75 for length normalization. "
                "SQLite stores passages in normalized tables."
            ),
        },
    )

    res = client.post(
        "/api/qa/ask",
        headers=h,
        json={"question": "What k1 and b parameters does Okapi BM25 use?", "retriever": "bm25"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["extraction_method"] == "heuristic_sentence_ranking"
    assert body["heuristic_answer"] is not None
    assert "1.5" in body["heuristic_answer"]["answer_text"]
    assert body["best_answer"] is None  # Never stores fake transformer answer
    assert body["verification"] is None
    assert body["verification_available"] is False
    assert body["verification_status"] == "AI verification unavailable"

    # History reload also preserves honest status and heuristic sentence
    hist_detail = client.get(f"/api/qa/history/{body['question_id']}", headers=h)
    assert hist_detail.status_code == 200
    hbody = hist_detail.json()
    assert hbody["heuristic_answer"] is not None
    assert "1.5" in hbody["heuristic_answer"]["answer_text"]
    assert hbody["verification_status"] == "AI verification unavailable"


def test_ask_unrelated_and_missing_evidence_never_fabricate(client):
    h, _ = register_and_login(client, "unrel@example.com")
    client.post(
        "/api/documents/text",
        headers=h,
        json={"title": "Chemistry", "text": "Water molecules consist of two hydrogen atoms bonded to one oxygen atom."},
    )

    res = client.post(
        "/api/qa/ask",
        headers=h,
        json={"question": "Who won the 2022 football world cup final?", "retriever": "both"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "no_relevant_passages"
    assert body["heuristic_answer"] is None
    assert body["best_answer"] is None
    assert body["verification_available"] is False
    assert body["verification_status"] == "AI verification unavailable"

    # Independent claim verification with no matching evidence & no cloud AI
    clm = client.post(
        "/api/verification/claim",
        headers=h,
        json={"claim": "Mars has three oceans of liquid chocolate.", "retriever": "bm25"},
    )
    assert clm.status_code == 200
    cbody = clm.json()
    assert cbody["verification_available"] is False
    assert cbody["verification_status"] == "AI verification unavailable"


def test_ask_cloud_failure_keeps_heuristic_extraction_and_marks_verification_unavailable(client):
    h, _ = register_and_login(client, "hf_fail@example.com")
    client.post(
        "/api/documents/text",
        headers=h,
        json={
            "title": "HF Paper",
            "text": "DistilBERT reduces BERT size by 40 percent while retaining 97 percent of language understanding capabilities.",
        },
    )
    client.put(
        "/api/settings",
        headers=h,
        json={
            "cloud_ai_consent": True,
            "operating_mode": "cloud",
            "cloud_base_url": "https://offline-space-example.invalid",
            "cloud_api_key": "test-key",
        },
    )

    with patch("app.routers.qa.call_remote_qa", side_effect=CloudAIError("Service unreachable")):
        res = client.post(
            "/api/qa/ask",
            headers=h,
            json={"question": "How much does DistilBERT reduce BERT size?", "use_cloud_ai": True},
        )
    assert res.status_code == 200
    body = res.json()
    assert body["cloud_status"] == "disconnected"
    assert body["best_answer"] is None
    assert body["heuristic_answer"] is not None
    assert "40 percent" in body["heuristic_answer"]["answer_text"]
    assert body["verification_available"] is False
    assert body["verification_status"] == "AI verification unavailable"


def test_hf_space_inference_app_syntax_and_required_files():
    """Validate hf_space/ deployment bundle without installing torch/transformers locally."""
    space_dir = Path(__file__).resolve().parents[1] / "hf_space"
    assert (space_dir / "app.py").exists()
    assert (space_dir / "requirements.txt").exists()
    assert (space_dir / "Dockerfile").exists()
    assert (space_dir / "README.md").exists()

    source = (space_dir / "app.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    func_names = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    assert {"health", "qa_extract", "nli_verify"}.issubset(func_names)
    assert "distilbert-base-cased-distilled-squad" in source
    assert "cross-encoder/nli-MiniLM2-L6-H768" in source
    assert "X-API-Key" in source

    readme = (space_dir / "README.md").read_text(encoding="utf-8")
    assert "sdk: docker" in readme
    assert "app_port: 7860" in readme
