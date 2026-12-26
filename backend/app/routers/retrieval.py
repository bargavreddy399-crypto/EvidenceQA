"""Information retrieval routes for TF-IDF, BM25, and side-by-side comparison."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Document, Passage, User
from ..schemas import (
    RetrievalAlgorithmResult,
    RetrievalCompareResponse,
    RetrievalSearchRequest,
    RetrievedPassageItem,
)
from ..services.activity import log_activity
from ..services.retrieval import (
    BM25Retriever,
    PassageRecord,
    ScoredPassage,
    TFIDFRetriever,
    compute_overlap,
)

router = APIRouter(prefix="/api/retrieval", tags=["Retrieval"])


def load_user_passages(
    db: Session,
    user_id: int,
    document_ids: list[int] | None = None,
) -> list[PassageRecord]:
    query = (
        db.query(Passage, Document)
        .join(Document, Passage.document_id == Document.id)
        .filter(Passage.user_id == user_id, Document.user_id == user_id)
    )
    if document_ids:
        query = query.filter(Passage.document_id.in_(document_ids))
    rows = query.order_by(Passage.document_id, Passage.passage_index).all()
    return [
        PassageRecord(
            passage_id=p.id,
            document_id=d.id,
            document_title=d.title,
            original_filename=d.original_filename,
            page_number=p.page_number,
            passage_index=p.passage_index,
            text=p.text,
            word_count=p.word_count,
        )
        for p, d in rows
    ]


def to_retrieved_item(sp: ScoredPassage) -> RetrievedPassageItem:
    return RetrievedPassageItem(
        passage_id=sp.passage.passage_id,
        document_id=sp.passage.document_id,
        document_title=sp.passage.document_title,
        original_filename=sp.passage.original_filename,
        page_number=sp.passage.page_number,
        passage_index=sp.passage.passage_index,
        text=sp.passage.text,
        word_count=sp.passage.word_count,
        algorithm=sp.algorithm,
        rank_position=sp.rank_position,
        score=sp.score,
        matched_terms=sp.matched_terms,
        execution_time_ms=sp.execution_time_ms,
    )


@router.post("/search", response_model=RetrievalCompareResponse)
def search_passages(
    payload: RetrievalSearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    passages = load_user_passages(db, current_user.id, payload.document_ids)
    if not passages:
        raise HTTPException(
            status_code=400,
            detail="No documents available to search. Please upload at least one document first.",
        )

    tfidf_block = None
    bm25_block = None
    tfidf_raw: list[ScoredPassage] = []
    bm25_raw: list[ScoredPassage] = []

    if payload.algorithm in ("tfidf", "both"):
        tfidf_engine = TFIDFRetriever(passages)
        tfidf_raw, tfidf_ms = tfidf_engine.search(payload.query, top_k=payload.top_k)
        tfidf_block = RetrievalAlgorithmResult(
            algorithm="tfidf",
            score_type="Cosine Similarity (0.0 – 1.0, L2-normalized TF-IDF)",
            score_note="Lexical retrieval similarity score — NOT an AI answer confidence percentage.",
            execution_time_ms=tfidf_ms,
            total_candidates=len(passages),
            results=[to_retrieved_item(r) for r in tfidf_raw],
        )

    if payload.algorithm in ("bm25", "both"):
        bm25_engine = BM25Retriever(passages, k1=1.5, b=0.75)
        bm25_raw, bm25_ms = bm25_engine.search(payload.query, top_k=payload.top_k)
        bm25_block = RetrievalAlgorithmResult(
            algorithm="bm25",
            score_type="Okapi BM25 Relevance Score (k1=1.5, b=0.75, unbounded)",
            score_note="Lexical retrieval relevance score — NOT an AI answer confidence percentage.",
            execution_time_ms=bm25_ms,
            total_candidates=len(passages),
            results=[to_retrieved_item(r) for r in bm25_raw],
        )

    overlap_count = None
    jaccard = None
    if payload.algorithm == "both":
        overlap_count, jaccard = compute_overlap(tfidf_raw, bm25_raw)

    log_activity(
        db,
        current_user.id,
        "retrieval_search",
        f"Ran {payload.algorithm.upper()} retrieval for '{payload.query[:60]}'",
        {"top_k": payload.top_k, "total_passages": len(passages)},
    )

    return RetrievalCompareResponse(
        query=payload.query,
        top_k=payload.top_k,
        total_passages_searched=len(passages),
        tfidf=tfidf_block,
        bm25=bm25_block,
        overlap_count=overlap_count,
        jaccard_overlap=jaccard,
    )
