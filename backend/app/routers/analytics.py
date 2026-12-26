"""Dashboard analytics and user activity history routes."""
import json

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_or_create_user_settings
from ..models import (
    ActivityHistory,
    Answer,
    Document,
    EvaluationResult,
    Passage,
    Question,
    RetrievalResult,
    User,
    VerificationResult,
)
from ..schemas import ActivityItemResponse, DashboardStatsResponse, QuestionHistoryItem
from ..services.cloud_client import resolve_cloud_config

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/dashboard", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_settings = get_or_create_user_settings(db, current_user)
    cloud_cfg = resolve_cloud_config(user_settings.cloud_base_url, user_settings.cloud_api_key)

    docs = db.query(Document).filter(Document.user_id == current_user.id).all()
    total_passages = db.query(Passage).filter(Passage.user_id == current_user.id).count()
    total_words = sum(d.word_count for d in docs)

    questions = (
        db.query(Question)
        .filter(Question.user_id == current_user.id)
        .order_by(Question.created_at.desc())
        .all()
    )
    total_answers = (
        db.query(Answer)
        .join(Question, Answer.question_id == Question.id)
        .filter(Question.user_id == current_user.id)
        .count()
    )
    verifications = (
        db.query(VerificationResult)
        .filter(VerificationResult.user_id == current_user.id)
        .all()
    )
    total_evaluations = (
        db.query(EvaluationResult)
        .filter(EvaluationResult.user_id == current_user.id)
        .count()
    )

    ver_breakdown = {"SUPPORTED": 0, "CONTRADICTED": 0, "INSUFFICIENT_EVIDENCE": 0}
    for v in verifications:
        ver_breakdown[v.label] = ver_breakdown.get(v.label, 0) + 1

    retriever_usage = {"tfidf": 0, "bm25": 0, "both": 0}
    for q in questions:
        retriever_usage[q.retriever_used] = retriever_usage.get(q.retriever_used, 0) + 1

    # Average retrieval execution times from actual saved retrieval_results
    rr_rows = (
        db.query(RetrievalResult.question_id, RetrievalResult.algorithm, RetrievalResult.execution_time_ms)
        .join(Question, RetrievalResult.question_id == Question.id)
        .filter(Question.user_id == current_user.id)
        .all()
    )
    seen_q_algo: dict[tuple[int, str], float] = {}
    for qid, algo, ms in rr_rows:
        seen_q_algo[(qid, algo)] = ms

    tfidf_times = [ms for (_, algo), ms in seen_q_algo.items() if algo == "tfidf"]
    bm25_times = [ms for (_, algo), ms in seen_q_algo.items() if algo == "bm25"]
    avg_times = {
        "tfidf": round(sum(tfidf_times) / len(tfidf_times), 3) if tfidf_times else 0.0,
        "bm25": round(sum(bm25_times) / len(bm25_times), 3) if bm25_times else 0.0,
    }

    recent_q_items: list[QuestionHistoryItem] = []
    for row in questions[:5]:
        best = next((a for a in row.answers if a.is_best), None)
        ver = row.verifications[0] if row.verifications else None
        recent_q_items.append(
            QuestionHistoryItem(
                id=row.id,
                question_text=row.question_text,
                retriever_used=row.retriever_used,
                mode_used=row.mode_used,
                top_k=row.top_k,
                execution_time_ms=row.execution_time_ms,
                status=row.status,
                error_message=row.error_message,
                best_answer_text=best.answer_text if best else None,
                best_answer_confidence=best.model_confidence if best else None,
                verification_label=ver.label if ver else None,
                retrieval_count=len(row.retrieval_results),
                created_at=row.created_at,
            )
        )

    acts = (
        db.query(ActivityHistory)
        .filter(ActivityHistory.user_id == current_user.id)
        .order_by(ActivityHistory.created_at.desc())
        .limit(10)
        .all()
    )
    recent_activity = [
        ActivityItemResponse(
            id=a.id,
            action_type=a.action_type,
            description=a.description,
            metadata=json.loads(a.metadata_json or "{}"),
            created_at=a.created_at,
        )
        for a in acts
    ]

    return DashboardStatsResponse(
        total_documents=len(docs),
        total_passages=total_passages,
        total_words=total_words,
        total_questions=len(questions),
        total_answers=total_answers,
        total_verifications=len(verifications),
        total_evaluations=total_evaluations,
        verification_breakdown=ver_breakdown,
        retriever_usage=retriever_usage,
        avg_retrieval_time_ms=avg_times,
        recent_questions=recent_q_items,
        recent_activity=recent_activity,
        operating_mode=user_settings.operating_mode,
        cloud_configured=bool(cloud_cfg.base_url),
        cloud_consent=user_settings.cloud_ai_consent,
    )
