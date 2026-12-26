"""Independent TF-IDF and Okapi BM25 ranking correctness and edge-case tests."""
from conftest import register_and_login


def test_tfidf_and_bm25_ranking_and_unrelated_query(client):
    h, _ = register_and_login(client, "ret@example.com")

    docs = [
        ("Photosynthesis Basics", "Photosynthesis is the biological process where plants convert sunlight, water, and carbon dioxide into glucose and oxygen inside chloroplasts."),
        ("Transformer Attention", "The Transformer architecture introduced by Vaswani in 2017 relies completely on multi-head self-attention mechanisms rather than recurrent networks."),
        ("SQLite Indexing", "SQLite uses B-tree indexes to speed up relational queries across normalized tables with foreign key constraints."),
    ]
    for title, text in docs:
        r = client.post("/api/documents/text", headers=h, json={"title": title, "text": text})
        assert r.status_code == 201

    # Compare both algorithms on a relevant query
    cmp = client.post(
        "/api/retrieval/search",
        headers=h,
        json={"query": "How do plants convert sunlight into glucose?", "algorithm": "both", "top_k": 10},
    )
    assert cmp.status_code == 200
    data = cmp.json()
    assert data["tfidf"]["results"][0]["document_title"] == "Photosynthesis Basics"
    assert data["bm25"]["results"][0]["document_title"] == "Photosynthesis Basics"
    assert data["tfidf"]["results"][0]["rank_position"] == 1
    assert data["bm25"]["results"][0]["rank_position"] == 1
    assert 0.0 < data["tfidf"]["results"][0]["score"] <= 1.0
    assert data["bm25"]["results"][0]["score"] > 0.0
    assert data["overlap_count"] >= 1
    assert "NOT an AI answer confidence" in data["tfidf"]["score_note"]

    # Unrelated query returns zero matched passages honestly
    unrel = client.post(
        "/api/retrieval/search",
        headers=h,
        json={"query": "recipe for chocolate souffle with vanilla custard", "algorithm": "both", "top_k": 10},
    )
    assert unrel.status_code == 200
    u_data = unrel.json()
    assert u_data["tfidf"]["results"] == []
    assert u_data["bm25"]["results"] == []
