"""User settings, operating mode, and remote Cloud AI health check routes."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, get_or_create_user_settings
from ..models import User
from ..schemas import (
    CloudHealthResponse,
    UserSettingsResponse,
    UserSettingsUpdateRequest,
)
from ..services.activity import log_activity
from ..services.cloud_client import check_cloud_health, resolve_cloud_config

router = APIRouter(prefix="/api/settings", tags=["Settings"])


def _serialize(s) -> UserSettingsResponse:
    return UserSettingsResponse(
        operating_mode=s.operating_mode,
        cloud_ai_consent=s.cloud_ai_consent,
        cloud_base_url=s.cloud_base_url,
        has_cloud_api_key=bool(s.cloud_api_key),
        default_retriever=s.default_retriever,
        top_k=s.top_k,
        entailment_threshold=s.entailment_threshold,
        contradiction_threshold=s.contradiction_threshold,
        min_margin=s.min_margin,
        theme=s.theme,
        updated_at=s.updated_at,
    )


@router.get("", response_model=UserSettingsResponse)
def get_settings_route(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = get_or_create_user_settings(db, current_user)
    return _serialize(s)


@router.put("", response_model=UserSettingsResponse)
def update_settings_route(
    payload: UserSettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = get_or_create_user_settings(db, current_user)

    if payload.cloud_ai_consent is not None:
        s.cloud_ai_consent = payload.cloud_ai_consent
        if not s.cloud_ai_consent and s.operating_mode == "cloud":
            s.operating_mode = "lightweight"

    if payload.operating_mode is not None:
        if payload.operating_mode == "cloud" and not s.cloud_ai_consent:
            raise HTTPException(
                status_code=400,
                detail="Please grant explicit privacy consent before activating Cloud AI Mode.",
            )
        s.operating_mode = payload.operating_mode

    if payload.cloud_base_url is not None:
        url = payload.cloud_base_url.strip().rstrip("/")
        if url and not (url.startswith("http://") or url.startswith("https://")):
            raise HTTPException(
                status_code=400,
                detail="Cloud AI server URL must start with http:// or https://",
            )
        s.cloud_base_url = url

    if payload.clear_cloud_api_key:
        s.cloud_api_key = ""
    elif payload.cloud_api_key is not None and payload.cloud_api_key.strip() != "":
        s.cloud_api_key = payload.cloud_api_key.strip()

    if payload.default_retriever is not None:
        s.default_retriever = payload.default_retriever
    if payload.top_k is not None:
        s.top_k = payload.top_k
    if payload.entailment_threshold is not None:
        s.entailment_threshold = payload.entailment_threshold
    if payload.contradiction_threshold is not None:
        s.contradiction_threshold = payload.contradiction_threshold
    if payload.min_margin is not None:
        s.min_margin = payload.min_margin
    if payload.theme is not None:
        s.theme = payload.theme

    db.commit()
    db.refresh(s)
    log_activity(
        db,
        current_user.id,
        "settings_update",
        f"Updated settings (mode={s.operating_mode}, retriever={s.default_retriever})",
    )
    return _serialize(s)


@router.get("/cloud-health", response_model=CloudHealthResponse)
def get_cloud_health(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = get_or_create_user_settings(db, current_user)
    cfg = resolve_cloud_config(s.cloud_base_url, s.cloud_api_key)
    if not s.cloud_ai_consent:
        return CloudHealthResponse(
            configured=bool(cfg.base_url),
            consent_enabled=False,
            operating_mode=s.operating_mode,
            reachable=False,
            status="consent_required",
            message="Privacy consent is off. Local documents will not be sent to external services.",
            remote_url=cfg.base_url,
        )

    health = check_cloud_health(cfg)
    return CloudHealthResponse(
        configured=bool(cfg.base_url),
        consent_enabled=True,
        operating_mode=s.operating_mode,
        reachable=health["reachable"],
        status=health["status"],
        message=health["message"],
        remote_url=cfg.base_url,
        models=health["models"],
        latency_ms=health["latency_ms"],
    )
