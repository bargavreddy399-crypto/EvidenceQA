"""Question Answering, history, and optional Cloud AI (BERT QA + NLI) routes."""
from datetime import datetime, timezone
import json
import math
import time

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_or_create_user_settings
from ..models import Answer, Document, Passage, Question, RetrievalResult, User, VerificationResult
from ..schemas import (
    AnswerItemResponse,
    AskQuestionRequest,
    BatchAIResultsImportRequest,
    HeuristicAnswerItem,
    QuestionAskResponse,
    QuestionHistoryItem,
    RetrievedPassageItem,
    VerificationItemResponse,
)
from ..services.activity import log_activity
from ..services.claim_builder import build_claim
from ..services.cloud_client import (
    CloudAIError,
    apply_nli_thresholds,
    call_remote_nli,
    call_remote_qa,
    resolve_cloud_config,
)
from ..services.retrieval import BM25Retriever, PassageRecord, TFIDFRetriever
from ..services.sentence_extractor import extract_top_sentences
from .retrieval import load_user_passages, to_retrieved_item

router = APIRouter(prefix="/api/qa", tags=["Question Answering"])


def _to_heuristic_item(es) -> HeuristicAnswerItem:
    return HeuristicAnswerItem(
        passage_id=es.passage_id,
        document_id=es.document_id,
        document_title=es.document_title,
        page_number=es.page_number,
        sentence_index=es.sentence_index,
        answer_text=es.answer_text,
        char_start=es.char_start,
        char_end=es.char_end,
        tfidf_score=es.tfidf_score,
        bm25_score=es.bm25_score,
        bm25_normalized=es.bm25_normalized,
        keyword_coverage=es.keyword_coverage,
        relevance_score=es.relevance_score,
        matched_terms=es.matched_terms,
        rank_position=es.rank_position,
        extraction_method=es.extraction_method,
        disclaimer=es.disclaimer,
    )


@router.post("/ask", response_model=QuestionAskResponse)
def ask_question(
    payload: AskQuestionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    total_start = time.perf_counter()
    user_settings = get_or_create_user_settings(db, current_user)
    passages = load_user_passages(db, current_user.id, payload.document_ids)
    if not passages:
        raise HTTPException(
            status_code=400,
            detail="No documents found. Please upload documents before asking questions.",
        )

    # Privacy guarantee: NEVER send private documents to external Cloud AI unless explicitly enabled
    wants_cloud = (
        payload.use_cloud_ai
        if payload.use_cloud_ai is not None
        else (user_settings.operating_mode == "cloud")
    )
    can_call_cloud = wants_cloud and user_settings.cloud_ai_consent

    # 1. Run retrieval independently
    tfidf_raw = []
    bm25_raw = []
    tfidf_ms = 0.0
    bm25_ms = 0.0

    if payload.retriever in ("tfidf", "both"):
        tfidf_raw, tfidf_ms = TFIDFRetriever(passages).search(payload.question, top_k=payload.top_k)
    if payload.retriever in ("bm25", "both"):
        bm25_raw, bm25_ms = BM25Retriever(passages, k1=1.5, b=0.75).search(
            payload.question, top_k=payload.top_k
        )

    # Persist question row
    question = Question(
        user_id=current_user.id,
        question_text=payload.question.strip(),
        retriever_used=payload.retriever,
        mode_used="cloud" if can_call_cloud else "lightweight",
        top_k=payload.top_k,
        document_ids_json=json.dumps(payload.document_ids or []),
        status="completed",
    )
    db.add(question)
    db.flush()

    for sp in tfidf_raw:
        db.add(
            RetrievalResult(
                question_id=question.id,
                passage_id=sp.passage.passage_id,
                document_id=sp.passage.document_id,
                algorithm="tfidf",
                rank_position=sp.rank_position,
                score=sp.score,
                matched_terms_json=json.dumps(sp.matched_terms),
                execution_time_ms=tfidf_ms,
            )
        )
    for sp in bm25_raw:
        db.add(
            RetrievalResult(
                question_id=question.id,
                passage_id=sp.passage.passage_id,
                document_id=sp.passage.document_id,
                algorithm="bm25",
                rank_position=sp.rank_position,
                score=sp.score,
                matched_terms_json=json.dumps(sp.matched_terms),
                execution_time_ms=bm25_ms,
            )
        )

    # Choose primary ranked passages for cloud QA
    primary_ranked = bm25_raw if (payload.retriever in ("bm25", "both") and bm25_raw) else tfidf_raw
    if not primary_ranked:
        elapsed = round((time.perf_counter() - total_start) * 1000, 3)
        question.execution_time_ms = elapsed
        question.status = "no_relevant_passages"
        question.error_message = "No matching passages contained the query terms."
        db.commit()
        db.refresh(question)
        return QuestionAskResponse(
            question_id=question.id,
            question_text=question.question_text,
            retriever_used=question.retriever_used,
            mode_used="lightweight",
            status="no_relevant_passages",
            message=(
                "No relevant passages matched your question keywords across your uploaded documents. "
                "Try rephrasing with key terms from the documents."
            ),
            cloud_status="consent_required" if (wants_cloud and not user_settings.cloud_ai_consent) else "not_requested",
            execution_time_ms=elapsed,
            extraction_method="none",
            extraction_time_ms=0.0,
            verification_available=False,
            verification_status="AI verification unavailable",
            heuristic_answer=None,
            heuristic_candidates=[],
            retrieved_tfidf=[to_retrieved_item(r) for r in tfidf_raw],
            retrieved_bm25=[to_retrieved_item(r) for r in bm25_raw],
            created_at=question.created_at,
        )

    # 2. Always compute CPU-friendly heuristic extractive sentence ranking locally
    h_best, h_candidates, h_ms = extract_top_sentences(
        payload.question,
        primary_ranked,
        top_n=3,
        max_passages=5,
    )
    heuristic_best_resp = _to_heuristic_item(h_best) if h_best else None
    heuristic_candidates_resp = [_to_heuristic_item(c) for c in h_candidates]

    best_answer_resp = None
    candidate_resps: list[AnswerItemResponse] = []
    verification_resp = None
    verification_available = False
    verification_status = "AI verification unavailable"
    extraction_method = "heuristic_sentence_ranking" if h_best else "none"
    cloud_status = "lightweight_only"
    status_label = "completed_lightweight"
    message = (
        "Lightweight Mode: Extracted the most relevant original sentence(s) via heuristic ranking "
        "(TF-IDF + BM25 + keyword coverage). AI verification unavailable until a remote inference "
        "server (Hugging Face Spaces or Google Colab) is connected in Settings."
    )

    if wants_cloud and not user_settings.cloud_ai_consent:
        cloud_status = "consent_required"
        message = (
            "Cloud AI consent is not enabled. Your documents were NOT sent externally. "
            "Showing local heuristic sentence extraction. AI verification unavailable."
        )
    elif can_call_cloud:
        config = resolve_cloud_config(user_settings.cloud_base_url, user_settings.cloud_api_key)
        if not config.base_url:
            cloud_status = "unconfigured"
            status_label = "completed_lightweight_cloud_unavailable"
            question.mode_used = "lightweight"
            message = (
                "Cloud AI Mode is enabled, but no remote inference URL (Hugging Face Spaces or Google Colab) "
                "is configured in Settings. Showing local heuristic sentence extraction. AI verification unavailable."
            )
        else:
            passage_payload = [
                {
                    "passage_id": r.passage.passage_id,
                    "text": r.passage.text,
                    "document_title": r.passage.document_title,
                    "page_number": r.passage.page_number,
                }
                for r in primary_ranked[: min(len(primary_ranked), 5)]
            ]
            try:
                qa_data = call_remote_qa(config, payload.question, passage_payload)
                candidates = qa_data.get("candidates", [])
                model_name = qa_data.get("model_name", "distilbert-base-cased-distilled-squad")

                if not candidates:
                    cloud_status = "connected"
                    status_label = "completed_no_answer"
                    message = "Remote QA model completed, but returned no valid answer span. Showing heuristic extraction fallback."
                else:
                    # Save candidates and pick best by model_confidence
                    passage_lookup = {r.passage.passage_id: r.passage for r in primary_ranked}
                    saved_answers: list[Answer] = []
                    best_idx = max(range(len(candidates)), key=lambda i: float(candidates[i].get("score", 0.0)))

                    for idx, cand in enumerate(candidates):
                        pid = cand.get("passage_id")
                        p_rec = passage_lookup.get(pid)
                        ans_row = Answer(
                            question_id=question.id,
                            passage_id=pid if p_rec else None,
                            answer_text=str(cand.get("answer", "")),
                            start_char=int(cand.get("start", 0)),
                            end_char=int(cand.get("end", 0)),
                            model_name=model_name,
                            model_confidence=float(cand.get("score", 0.0)),
                            is_best=(idx == best_idx),
                            source_document_title=p_rec.document_title if p_rec else str(cand.get("document_title", "")),
                            page_number=p_rec.page_number if p_rec else cand.get("page_number"),
                        )
                        db.add(ans_row)
                        saved_answers.append(ans_row)
                    db.flush()

                    candidate_resps = [AnswerItemResponse.model_validate(a) for a in saved_answers]
                    best_answer_row = saved_answers[best_idx]
                    best_answer_resp = AnswerItemResponse.model_validate(best_answer_row)
                    extraction_method = "transformer_qa"
                    cloud_status = "connected"
                    status_label = "completed_cloud"
                    message = f"Extracted best answer with remote transformer QA ({model_name})."

                    # 3. Run NLI evidence verification on the best answer
                    claim_text = build_claim(payload.question, best_answer_row.answer_text)
                    evidence_passage = (
                        passage_lookup.get(best_answer_row.passage_id)
                        if best_answer_row.passage_id
                        else primary_ranked[0].passage
                    )
                    nli_data = call_remote_nli(
                        config=config,
                        claim=claim_text,
                        evidence_items=[
                            {
                                "passage_id": evidence_passage.passage_id,
                                "text": evidence_passage.text,
                                "document_title": evidence_passage.document_title,
                                "page_number": evidence_passage.page_number,
                            }
                        ],
                        entailment_threshold=user_settings.entailment_threshold,
                        contradiction_threshold=user_settings.contradiction_threshold,
                        min_margin=user_settings.min_margin,
                    )
                    nli_results = nli_data.get("results", [])
                    nli_model = nli_data.get("model_name", "cross-encoder/nli-MiniLM2-L6-H768")
                    if nli_results:
                        res0 = nli_results[0]
                        ent = float(res0.get("entailment", 0.0))
                        con = float(res0.get("contradiction", 0.0))
                        neu = float(res0.get("neutral", 0.0))
                        label, explanation = apply_nli_thresholds(
                            ent,
                            con,
                            neu,
                            user_settings.entailment_threshold,
                            user_settings.contradiction_threshold,
                            user_settings.min_margin,
                        )
                        v_row = VerificationResult(
                            user_id=current_user.id,
                            question_id=question.id,
                            answer_id=best_answer_row.id,
                            passage_id=evidence_passage.passage_id,
                            is_independent_claim=False,
                            claim_text=claim_text,
                            evidence_text=evidence_passage.text,
                            source_document_title=evidence_passage.document_title,
                            page_number=evidence_passage.page_number,
                            label=label,
                            entailment_prob=ent,
                            contradiction_prob=con,
                            neutral_prob=neu,
                            entailment_threshold=user_settings.entailment_threshold,
                            contradiction_threshold=user_settings.contradiction_threshold,
                            min_margin=user_settings.min_margin,
                            model_name=nli_model,
                            explanation=explanation,
                        )
                        db.add(v_row)
                        db.flush()
                        verification_resp = VerificationItemResponse.model_validate(v_row)
                        verification_available = True
                        verification_status = label
                        message = f"Extracted answer via {model_name} and verified evidence as {label} via {nli_model}."
            except CloudAIError as exc:
                cloud_status = "disconnected"
                status_label = "completed_lightweight_cloud_unavailable"
                question.mode_used = "lightweight"
                question.error_message = str(exc)
                verification_available = False
                verification_status = "AI verification unavailable"
                message = (
                    f"Remote AI inference server is unavailable ({exc}). "
                    "Showing local heuristic sentence extraction only. AI verification unavailable — no predictions were fabricated."
                )

    elapsed_ms = round((time.perf_counter() - total_start) * 1000, 3)
    question.execution_time_ms = elapsed_ms
    question.status = status_label
    db.commit()
    db.refresh(question)

    log_activity(
        db,
        current_user.id,
        "question_asked",
        f"Asked: '{question.question_text[:70]}' ({question.mode_used})",
        {"question_id": question.id, "retriever": question.retriever_used, "status": status_label},
    )

    return QuestionAskResponse(
        question_id=question.id,
        question_text=question.question_text,
        retriever_used=question.retriever_used,
        mode_used=question.mode_used,
        status=status_label,
        message=message,
        cloud_status=cloud_status,
        execution_time_ms=elapsed_ms,
        extraction_method=extraction_method,
        extraction_time_ms=h_ms,
        verification_available=verification_available,
        verification_status=verification_status,
        heuristic_answer=heuristic_best_resp,
        heuristic_candidates=heuristic_candidates_resp,
        retrieved_tfidf=[to_retrieved_item(r) for r in tfidf_raw],
        retrieved_bm25=[to_retrieved_item(r) for r in bm25_raw],
        best_answer=best_answer_resp,
        candidate_answers=candidate_resps,
        verification=verification_resp,
        created_at=question.created_at,
    )


@router.get("/history", response_model=list[QuestionHistoryItem])
def list_question_history(
    q: str = Query(default="", max_length=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    questions = (
        db.query(Question)
        .filter(Question.user_id == current_user.id)
        .order_by(Question.created_at.desc())
        .all()
    )
    term = q.strip().lower()
    items: list[QuestionHistoryItem] = []
    for row in questions:
        if term and term not in row.question_text.lower():
            continue
        best = next((a for a in row.answers if a.is_best), None)
        ver = row.verifications[0] if row.verifications else None
        items.append(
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
    return items


def _normalize_text(text: str) -> str:
    return " ".join((text or "").strip().lower().split())


def _build_question_response(db: Session, row: Question, message_override: str | None = None) -> QuestionAskResponse:
    tfidf_items: list[RetrievedPassageItem] = []
    bm25_items: list[RetrievedPassageItem] = []
    for rr in sorted(row.retrieval_results, key=lambda x: (x.algorithm, x.rank_position)):
        p = db.query(Passage).filter(Passage.id == rr.passage_id).first()
        d = db.query(Document).filter(Document.id == rr.document_id).first()
        if not p or not d:
            continue
        item = RetrievedPassageItem(
            passage_id=p.id,
            document_id=d.id,
            document_title=d.title,
            original_filename=d.original_filename,
            page_number=p.page_number,
            passage_index=p.passage_index,
            text=p.text,
            word_count=p.word_count,
            algorithm=rr.algorithm,
            rank_position=rr.rank_position,
            score=rr.score,
            matched_terms=json.loads(rr.matched_terms_json or "[]"),
            execution_time_ms=rr.execution_time_ms,
        )
        if rr.algorithm == "tfidf":
            tfidf_items.append(item)
        else:
            bm25_items.append(item)

    answers = [AnswerItemResponse.model_validate(a) for a in row.answers]
    best = next((a for a in answers if a.is_best), None)
    ver = VerificationItemResponse.model_validate(row.verifications[0]) if row.verifications else None

    # Recompute lightweight heuristic sentence extraction from saved passages
    primary_items = bm25_items if bm25_items else tfidf_items
    p_records = [
        PassageRecord(
            passage_id=it.passage_id,
            document_id=it.document_id,
            document_title=it.document_title,
            original_filename=it.original_filename,
            page_number=it.page_number,
            passage_index=it.passage_index,
            text=it.text,
            word_count=it.word_count,
        )
        for it in primary_items[:5]
    ]
    h_best, h_cands, h_ms = extract_top_sentences(row.question_text, p_records, top_n=3, max_passages=5)
    extraction_method = "transformer_qa" if best else ("heuristic_sentence_ranking" if h_best else "none")
    cloud_status = (
        "browser" if row.mode_used == "browser" else "colab_batch_imported"
        if row.status == "completed_colab_batch"
        else ("connected" if row.mode_used == "cloud" else "lightweight_only")
    )

    return QuestionAskResponse(
        question_id=row.id,
        question_text=row.question_text,
        retriever_used=row.retriever_used,
        mode_used=row.mode_used,
        status=row.status,
        message=message_override or row.error_message or "Loaded from question history.",
        cloud_status=cloud_status,
        execution_time_ms=row.execution_time_ms,
        extraction_method=extraction_method,
        extraction_time_ms=h_ms,
        verification_available=ver is not None,
        verification_status=ver.label if ver else "AI verification unavailable",
        heuristic_answer=_to_heuristic_item(h_best) if h_best else None,
        heuristic_candidates=[_to_heuristic_item(c) for c in h_cands],
        retrieved_tfidf=tfidf_items,
        retrieved_bm25=bm25_items,
        best_answer=best,
        candidate_answers=answers,
        verification=ver,
        created_at=row.created_at,
    )


@router.get("/history/{question_id}", response_model=QuestionAskResponse)
def get_question_detail(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(Question)
        .filter(Question.id == question_id, Question.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Question record not found.")
    return _build_question_response(db, row)


@router.get("/history/{question_id}/export-ai-request")
def export_ai_request(
    question_id: int,
    max_passages: int = Query(default=5, ge=1, le=10),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Export a saved question and its top retrieved passages as a Colab batch JSON request."""
    row = (
        db.query(Question)
        .filter(Question.id == question_id, Question.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Question record not found.")

    user_settings = get_or_create_user_settings(db, current_user)

    # Order BM25 results first, then TF-IDF fallback, deduplicated by passage_id
    bm25_rr = sorted(
        [r for r in row.retrieval_results if r.algorithm == "bm25"],
        key=lambda x: x.rank_position,
    )
    tfidf_rr = sorted(
        [r for r in row.retrieval_results if r.algorithm == "tfidf"],
        key=lambda x: x.rank_position,
    )
    ordered = bm25_rr + tfidf_rr

    passages_payload = []
    seen: set[int] = set()
    for rr in ordered:
        if rr.passage_id in seen:
            continue
        p = db.query(Passage).filter(Passage.id == rr.passage_id).first()
        d = db.query(Document).filter(Document.id == rr.document_id).first()
        if not p or not d:
            continue
        seen.add(rr.passage_id)
        passages_payload.append(
            {
                "passage_id": p.id,
                "document_id": d.id,
                "document_title": d.title,
                "page_number": p.page_number,
                "passage_index": p.passage_index,
                "text": p.text,
            }
        )
        if len(passages_payload) >= max_passages:
            break

    if not passages_payload:
        raise HTTPException(
            status_code=400,
            detail="No retrieved passages are attached to this question. Cannot export an AI request.",
        )

    export_data = {
        "schema_version": "evidenceqa_ai_batch_v1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "question_id": row.id,
        "question_text": row.question_text,
        "retriever_used": row.retriever_used,
        "thresholds": {
            "entailment_threshold": user_settings.entailment_threshold,
            "contradiction_threshold": user_settings.contradiction_threshold,
            "min_margin": user_settings.min_margin,
        },
        "passages": passages_payload,
    }
    filename = f"evidenceqa_ai_request_{row.id}.json"
    return Response(
        content=json.dumps(export_data, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/history/{question_id}/import-ai-results", response_model=QuestionAskResponse)
def import_ai_results(
    question_id: int,
    payload: BatchAIResultsImportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Validate and persist real AI batch inference results exported from Google Colab."""
    row = (
        db.query(Question)
        .filter(Question.id == question_id, Question.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Question record not found.")

    browser = payload.schema_version == "evidenceqa_browser_v1"
    if browser:
        v_browser = payload.verification
        if (len(payload.candidates) != 1 or v_browser is None or not v_browser.claim.strip()
                or v_browser.passage_id != payload.candidates[0].passage_id
                or abs(v_browser.entailment + v_browser.contradiction + v_browser.neutral - 1) > 0.001):
            raise HTTPException(status_code=400, detail="Invalid browser verification or source.")
        if row.mode_used != "lightweight" or db.query(Answer).filter(Answer.question_id == row.id).first():
            raise HTTPException(status_code=409, detail="This question already has a model result.")
        payload.qa_model_name = "onnx-community/mobilebert-uncased-squad-v2-ONNX"
        v_browser.model_name = "Xenova/mobilebert-uncased-mnli"
    elif payload.schema_version != "evidenceqa_ai_batch_v1":
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported schema_version '{payload.schema_version}'. Expected 'evidenceqa_ai_batch_v1'.",
        )

    if payload.question_id != row.id:
        raise HTTPException(
            status_code=400,
            detail=f"Results file belongs to question #{payload.question_id}, but you are importing into question #{row.id}.",
        )

    if _normalize_text(payload.question_text) != _normalize_text(row.question_text):
        raise HTTPException(
            status_code=400,
            detail="Question text inside the imported JSON does not match the original question in EvidenceQA.",
        )

    # Build lookup of the exact source passages retrieved for this question
    valid_passage_ids = {rr.passage_id for rr in row.retrieval_results}
    passage_map: dict[int, tuple[Passage, Document]] = {}
    for pid in valid_passage_ids:
        p = db.query(Passage).filter(Passage.id == pid, Passage.user_id == current_user.id).first()
        if p:
            d = db.query(Document).filter(Document.id == p.document_id, Document.user_id == current_user.id).first()
            if d:
                passage_map[pid] = (p, d)

    if not passage_map:
        raise HTTPException(status_code=400, detail="Original source passages for this question were deleted or unavailable.")

    # Validate every candidate answer span against its actual source passage text
    validated_candidates: list[tuple[Passage, Document, str, int, int, float]] = []
    for cand in payload.candidates:
        if cand.passage_id not in passage_map:
            raise HTTPException(
                status_code=400,
                detail=f"Candidate references passage #{cand.passage_id}, which was not retrieved for question #{row.id}.",
            )
        if not math.isfinite(cand.score):
            raise HTTPException(status_code=400, detail="Candidate confidence score must be a finite number.")

        p_obj, d_obj = passage_map[cand.passage_id]
        ans_clean = cand.answer.strip()
        if not ans_clean:
            raise HTTPException(status_code=400, detail="Candidate answer text cannot be empty.")

        # Verify answer span actually exists in source passage text
        start_idx = cand.start
        end_idx = cand.end
        slice_matches = (
            0 <= start_idx < end_idx <= len(p_obj.text)
            and p_obj.text[start_idx:end_idx].lower() == ans_clean.lower()
        )
        if not slice_matches:
            found_at = p_obj.text.lower().find(ans_clean.lower())
            if found_at == -1:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Answer span '{ans_clean[:80]}' was not found inside source passage "
                        f"#{p_obj.id} ('{d_obj.title}'). Import rejected to prevent ungrounded answers."
                    ),
                )
            start_idx = found_at
            end_idx = found_at + len(ans_clean)

        validated_candidates.append((p_obj, d_obj, p_obj.text[start_idx:end_idx], start_idx, end_idx, float(cand.score)))

    # Validate NLI verification payload if included
    user_settings = get_or_create_user_settings(db, current_user)
    validated_nli = None
    if payload.verification is not None:
        v = payload.verification
        if v.passage_id not in passage_map:
            raise HTTPException(
                status_code=400,
                detail=f"Verification references passage #{v.passage_id}, which was not retrieved for question #{row.id}.",
            )
        if not (math.isfinite(v.entailment) and math.isfinite(v.contradiction) and math.isfinite(v.neutral)):
            raise HTTPException(status_code=400, detail="Verification probabilities must be finite numbers.")
        prob_sum = v.entailment + v.contradiction + v.neutral
        if not (0.90 <= prob_sum <= 1.10):
            raise HTTPException(
                status_code=400,
                detail=f"Verification probabilities must sum to ~1.0 (received {prob_sum:.3f}).",
            )
        label, explanation = apply_nli_thresholds(
            v.entailment,
            v.contradiction,
            v.neutral,
            user_settings.entailment_threshold,
            user_settings.contradiction_threshold,
            user_settings.min_margin,
        )
        validated_nli = (v, label, explanation)

    # Atomically replace prior answers/verifications for this question
    db.query(VerificationResult).filter(VerificationResult.question_id == row.id).delete()
    db.query(Answer).filter(Answer.question_id == row.id).delete()
    db.flush()

    best_idx = max(range(len(validated_candidates)), key=lambda i: validated_candidates[i][5])
    saved_answers: list[Answer] = []
    for idx, (p_obj, d_obj, exact_span, s_idx, e_idx, conf) in enumerate(validated_candidates):
        ans_row = Answer(
            question_id=row.id,
            passage_id=p_obj.id,
            answer_text=exact_span,
            start_char=s_idx,
            end_char=e_idx,
            model_name=payload.qa_model_name.strip() or "bert-large-uncased-whole-word-masking-finetuned-squad",
            model_confidence=conf,
            is_best=(idx == best_idx),
            source_document_title=d_obj.title,
            page_number=p_obj.page_number,
        )
        db.add(ans_row)
        saved_answers.append(ans_row)
    db.flush()

    best_ans = saved_answers[best_idx]
    ver_msg = "without NLI verification"
    if validated_nli is not None:
        v_in, label, explanation = validated_nli
        vp_obj, vd_obj = passage_map[v_in.passage_id]
        claim_text = v_in.claim.strip() or build_claim(row.question_text, best_ans.answer_text)
        v_row = VerificationResult(
            user_id=current_user.id,
            question_id=row.id,
            answer_id=best_ans.id,
            passage_id=vp_obj.id,
            is_independent_claim=False,
            claim_text=claim_text,
            evidence_text=vp_obj.text,
            source_document_title=vd_obj.title,
            page_number=vp_obj.page_number,
            label=label,
            entailment_prob=float(v_in.entailment),
            contradiction_prob=float(v_in.contradiction),
            neutral_prob=float(v_in.neutral),
            entailment_threshold=user_settings.entailment_threshold,
            contradiction_threshold=user_settings.contradiction_threshold,
            min_margin=user_settings.min_margin,
            model_name=v_in.model_name.strip() or "cross-encoder/nli-deberta-v3-base",
            explanation=explanation,
        )
        db.add(v_row)
        ver_msg = f"and verified as {label}"

    row.mode_used = "browser" if browser else "cloud"
    row.status = "completed_browser" if browser else "completed_colab_batch"
    row.error_message = ""
    db.commit()
    db.refresh(row)

    log_activity(
        db,
        current_user.id,
        "browser_inference" if browser else "colab_batch_import",
        f"Browser AI saved for question #{row.id}" if browser else f"Imported real Colab AI results for question #{row.id} ({ver_msg})",
        {"question_id": row.id, "qa_model": best_ans.model_name},
    )
    return _build_question_response(
        db,
        row,
        message_override="Browser AI · MobileBERT answer and verification saved. Check the claim against the source." if browser else (
            f"Validated and imported real AI results for question #{row.id} "
            f"({best_ans.model_name}, {ver_msg}). Saved to SQLite and Question History."
        ),
    )


@router.delete("/history/{question_id}")
def delete_question_history(
    question_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(Question)
        .filter(Question.id == question_id, Question.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Question record not found.")
    db.delete(row)
    db.commit()
    log_activity(db, current_user.id, "question_delete", f"Deleted question #{question_id} from history")
    return {"message": "Question deleted from history."}
