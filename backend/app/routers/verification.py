"""Independent claim verification and verification history routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_or_create_user_settings
from ..models import User, VerificationResult
from ..schemas import (
    IndependentClaimRequest,
    IndependentClaimResponse,
    VerificationItemResponse,
)
from ..services.activity import log_activity
from ..services.cloud_client import (
    CloudAIError,
    apply_nli_thresholds,
    call_remote_nli,
    resolve_cloud_config,
)
from ..services.retrieval import BM25Retriever, TFIDFRetriever
from .retrieval import load_user_passages, to_retrieved_item

router = APIRouter(prefix="/api/verification", tags=["Evidence Verification"])


@router.post("/claim", response_model=IndependentClaimResponse)
def verify_independent_claim(
    payload: IndependentClaimRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user_settings = get_or_create_user_settings(db, current_user)
    passages = load_user_passages(db, current_user.id, payload.document_ids)
    if not passages:
        raise HTTPException(
            status_code=400,
            detail="No uploaded documents found. Please upload documents to verify claims against.",
        )

    if payload.retriever == "tfidf":
        ranked, _ = TFIDFRetriever(passages).search(payload.claim, top_k=payload.top_k)
    else:
        ranked, _ = BM25Retriever(passages, k1=1.5, b=0.75).search(payload.claim, top_k=payload.top_k)

    retrieved_items = [to_retrieved_item(r) for r in ranked]
    if not ranked:
        return IndependentClaimResponse(
            status="no_evidence_passages",
            message="No passage matched the claim. Try a name or keyword from your document. The model did not run.",
            cloud_status="lightweight_only",
            verification_available=False,
            verification_status="NO_EVIDENCE_RETRIEVED",
            claim=payload.claim,
            retrieved_evidence=[],
        )

    if payload.browser_only or payload.browser_scores is not None:
        scores = payload.browser_scores
        if scores is None:
            return IndependentClaimResponse(
                status="browser_pending", cloud_status="not_requested",
                message="Local evidence retrieved for browser verification.",
                claim=payload.claim, retrieved_evidence=retrieved_items,
            )
        if scores.passage_id != ranked[0].passage.passage_id:
            raise HTTPException(status_code=409, detail="Evidence changed. Verify again.")
        if abs(scores.entailment + scores.contradiction + scores.neutral - 1) > 0.001:
            raise HTTPException(status_code=400, detail="Invalid browser probability sum.")
        nli_data = {"model_name": "Xenova/mobilebert-uncased-mnli", "results": [scores.model_dump()]}
    else:
        if not user_settings.cloud_ai_consent or user_settings.operating_mode != "cloud":
            return IndependentClaimResponse(
                status="evidence_retrieved_cloud_inactive",
                message=(
                    "AI verification unavailable: Cloud AI Mode (with privacy consent) is not active, "
                    "so NLI verification was NOT run and no label was fabricated. Showing top retrieved candidate evidence passages."
                ),
                cloud_status="consent_required" if not user_settings.cloud_ai_consent else "lightweight_only",
                verification_available=False,
                verification_status="AI verification unavailable",
                claim=payload.claim,
                retrieved_evidence=retrieved_items,
            )

        config = resolve_cloud_config(user_settings.cloud_base_url, user_settings.cloud_api_key)
        if not config.base_url:
            return IndependentClaimResponse(
                status="evidence_retrieved_cloud_unconfigured",
                message=(
                    "AI verification unavailable: No remote inference URL (Hugging Face Spaces or Google Colab) "
                    "is configured in Settings. Showing top retrieved evidence passages without fabricating an NLI label."
                ),
                cloud_status="unconfigured",
                verification_available=False,
                verification_status="AI verification unavailable",
                claim=payload.claim,
                retrieved_evidence=retrieved_items,
            )

        ev_payload = [
            {
                "passage_id": r.passage.passage_id,
                "text": r.passage.text,
                "document_title": r.passage.document_title,
                "page_number": r.passage.page_number,
            }
            for r in ranked
        ]

        try:
            nli_data = call_remote_nli(
                config=config,
                claim=payload.claim,
                evidence_items=ev_payload,
                entailment_threshold=user_settings.entailment_threshold,
                contradiction_threshold=user_settings.contradiction_threshold,
                min_margin=user_settings.min_margin,
            )
        except CloudAIError as exc:
            return IndependentClaimResponse(
                status="cloud_unavailable",
                message=(
                    f"AI verification unavailable: Remote NLI server could not be reached ({exc}). "
                    "Showing retrieved passages only; no verification decision was fabricated."
                ),
                cloud_status="disconnected",
                verification_available=False,
                verification_status="AI verification unavailable",
                claim=payload.claim,
                retrieved_evidence=retrieved_items,
            )

    raw_results = nli_data.get("results", [])
    nli_model = nli_data.get("model_name", "cross-encoder/nli-deberta-v3-base")
    passage_lookup = {r.passage.passage_id: r.passage for r in ranked}
    saved_verifications: list[VerificationResult] = []

    for res in raw_results:
        pid = res.get("passage_id")
        p_rec = passage_lookup.get(pid) or ranked[0].passage
        ent = float(res.get("entailment", 0.0))
        con = float(res.get("contradiction", 0.0))
        neu = float(res.get("neutral", 0.0))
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
            question_id=None,
            answer_id=None,
            passage_id=p_rec.passage_id,
            is_independent_claim=True,
            claim_text=payload.claim.strip(),
            evidence_text=p_rec.text,
            source_document_title=p_rec.document_title,
            page_number=p_rec.page_number,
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
        saved_verifications.append(v_row)

    db.commit()
    for v in saved_verifications:
        db.refresh(v)

    # Pick strongest decisive verification (prefer SUPPORTED or CONTRADICTED with highest probability)
    primary_ver = None
    if saved_verifications:
        def _rank_key(v: VerificationResult):
            if v.label == "CONTRADICTED":
                return (2, v.contradiction_prob)
            if v.label == "SUPPORTED":
                return (2, v.entailment_prob)
            return (1, max(v.entailment_prob, v.contradiction_prob))
        primary_ver = max(saved_verifications, key=_rank_key)

    log_activity(
        db,
        current_user.id,
        "claim_verification",
        f"Verified claim: '{payload.claim[:60]}' -> {primary_ver.label if primary_ver else 'NONE'}",
    )

    return IndependentClaimResponse(
        status="verified",
        message=(
            "Browser AI · MobileBERT checked the first 180 words of the top passage."
            if payload.browser_scores is not None else f"Verified claim against {len(saved_verifications)} retrieved passage(s) using {nli_model}."
        ),
        cloud_status="browser" if payload.browser_scores is not None else "connected",
        verification_available=primary_ver is not None,
        verification_status=primary_ver.label if primary_ver else "AI verification unavailable",
        claim=payload.claim,
        retrieved_evidence=retrieved_items,
        verification=VerificationItemResponse.model_validate(primary_ver) if primary_ver else None,
        passage_verifications=[VerificationItemResponse.model_validate(v) for v in saved_verifications],
    )


@router.get("/history", response_model=list[VerificationItemResponse])
def list_verifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(VerificationResult)
        .filter(VerificationResult.user_id == current_user.id)
        .order_by(VerificationResult.created_at.desc())
        .all()
    )
    return [VerificationItemResponse.model_validate(r) for r in rows]


@router.delete("/{verification_id}")
def delete_verification(
    verification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(VerificationResult)
        .filter(VerificationResult.id == verification_id, VerificationResult.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Verification record not found.")
    db.delete(row)
    db.commit()
    return {"message": "Verification record deleted."}
