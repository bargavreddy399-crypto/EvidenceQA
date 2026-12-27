"""Pydantic v2 request and response schemas for EvidenceQA."""
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ---------------------------------------------------------------------------
# Auth & User
# ---------------------------------------------------------------------------
class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=72)
    institution: str = Field(default="", max_length=180)
    bio: str = Field(default="", max_length=600)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = v.strip().lower()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Please enter a valid email address.")
        return v

    @field_validator("full_name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return v


class UserLoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    institution: str = Field(default="", max_length=180)
    bio: str = Field(default="", max_length=600)


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=72)
    new_password: str = Field(..., min_length=6, max_length=72)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: str
    role: str
    institution: str
    bio: str
    created_at: datetime
    updated_at: datetime


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ---------------------------------------------------------------------------
# User Settings & Cloud Status
# ---------------------------------------------------------------------------
class UserSettingsResponse(BaseModel):
    operating_mode: Literal["lightweight", "cloud"]
    cloud_ai_consent: bool
    cloud_base_url: str
    has_cloud_api_key: bool
    default_retriever: Literal["tfidf", "bm25"]
    top_k: int
    entailment_threshold: float
    contradiction_threshold: float
    min_margin: float
    theme: Literal["light", "dark"]
    updated_at: datetime


class UserSettingsUpdateRequest(BaseModel):
    operating_mode: Literal["lightweight", "cloud"] | None = None
    cloud_ai_consent: bool | None = None
    cloud_base_url: str | None = Field(default=None, max_length=500)
    cloud_api_key: str | None = Field(default=None, max_length=500)
    clear_cloud_api_key: bool = False
    default_retriever: Literal["tfidf", "bm25"] | None = None
    top_k: int | None = Field(default=None, ge=1, le=25)
    entailment_threshold: float | None = Field(default=None, ge=0.1, le=0.99)
    contradiction_threshold: float | None = Field(default=None, ge=0.1, le=0.99)
    min_margin: float | None = Field(default=None, ge=0.0, le=0.5)
    theme: Literal["light", "dark"] | None = None


class CloudHealthResponse(BaseModel):
    configured: bool
    consent_enabled: bool
    operating_mode: str
    reachable: bool
    status: str  # connected, disconnected, unconfigured, consent_required
    message: str
    remote_url: str
    models: dict[str, Any] = Field(default_factory=dict)
    latency_ms: float | None = None


# ---------------------------------------------------------------------------
# Documents & Passages
# ---------------------------------------------------------------------------
class PastedTextUploadRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    text: str = Field(..., min_length=10)


class PassageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int
    passage_index: int
    page_number: int | None
    text: str
    word_count: int
    char_start: int
    char_end: int


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    word_count: int
    page_count: int | None
    passage_count: int
    content_preview: str
    created_at: datetime


class DocumentDetailResponse(DocumentResponse):
    content_text: str
    passages: list[PassageResponse] = Field(default_factory=list)


class MultiUploadItemResult(BaseModel):
    filename: str
    success: bool
    document: DocumentResponse | None = None
    error: str | None = None


class MultiUploadResponse(BaseModel):
    uploaded: int
    failed: int
    results: list[MultiUploadItemResult]


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
class RetrievalSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    algorithm: Literal["tfidf", "bm25", "both"] = "bm25"
    top_k: int = Field(default=10, ge=1, le=25)
    document_ids: list[int] | None = None


class RetrievedPassageItem(BaseModel):
    passage_id: int
    document_id: int
    document_title: str
    original_filename: str
    page_number: int | None
    passage_index: int
    text: str
    word_count: int
    algorithm: str
    rank_position: int
    score: float
    matched_terms: list[str]
    execution_time_ms: float


class RetrievalAlgorithmResult(BaseModel):
    algorithm: str
    score_type: str
    score_note: str
    execution_time_ms: float
    total_candidates: int
    results: list[RetrievedPassageItem]


class RetrievalCompareResponse(BaseModel):
    query: str
    top_k: int
    total_passages_searched: int
    tfidf: RetrievalAlgorithmResult | None = None
    bm25: RetrievalAlgorithmResult | None = None
    overlap_count: int | None = None
    jaccard_overlap: float | None = None


# ---------------------------------------------------------------------------
# QA & Verification
# ---------------------------------------------------------------------------
class AskQuestionRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)
    retriever: Literal["tfidf", "bm25", "both"] = "bm25"
    top_k: int = Field(default=10, ge=1, le=25)
    document_ids: list[int] | None = None
    use_cloud_ai: bool | None = None  # Only allowed if user consent is enabled


class AnswerItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    passage_id: int | None
    answer_text: str
    start_char: int
    end_char: int
    model_name: str
    model_confidence: float
    is_best: bool
    source_document_title: str
    page_number: int | None
    created_at: datetime


class VerificationItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int | None
    answer_id: int | None
    passage_id: int | None
    is_independent_claim: bool
    claim_text: str
    evidence_text: str
    source_document_title: str
    page_number: int | None
    label: str
    entailment_prob: float
    contradiction_prob: float
    neutral_prob: float
    entailment_threshold: float
    contradiction_threshold: float
    min_margin: float
    model_name: str
    explanation: str
    created_at: datetime


class HeuristicAnswerItem(BaseModel):
    passage_id: int
    document_id: int
    document_title: str
    page_number: int | None
    sentence_index: int
    answer_text: str
    char_start: int
    char_end: int
    tfidf_score: float
    bm25_score: float
    bm25_normalized: float
    keyword_coverage: float
    relevance_score: float
    matched_terms: list[str]
    rank_position: int
    extraction_method: str
    disclaimer: str


class QuestionAskResponse(BaseModel):
    question_id: int
    question_text: str
    retriever_used: str
    mode_used: str
    status: str
    message: str
    cloud_status: str
    execution_time_ms: float
    extraction_method: str = "none"
    extraction_time_ms: float = 0.0
    verification_available: bool = False
    verification_status: str = "AI verification unavailable"
    heuristic_answer: HeuristicAnswerItem | None = None
    heuristic_candidates: list[HeuristicAnswerItem] = Field(default_factory=list)
    retrieved_tfidf: list[RetrievedPassageItem] = Field(default_factory=list)
    retrieved_bm25: list[RetrievedPassageItem] = Field(default_factory=list)
    best_answer: AnswerItemResponse | None = None
    candidate_answers: list[AnswerItemResponse] = Field(default_factory=list)
    verification: VerificationItemResponse | None = None
    created_at: datetime


class QuestionHistoryItem(BaseModel):
    id: int
    question_text: str
    retriever_used: str
    mode_used: str
    top_k: int
    execution_time_ms: float
    status: str
    error_message: str
    best_answer_text: str | None = None
    best_answer_confidence: float | None = None
    verification_label: str | None = None
    retrieval_count: int = 0
    created_at: datetime


class BrowserClaimScores(BaseModel):
    passage_id: int
    entailment: float = Field(ge=0, le=1)
    contradiction: float = Field(ge=0, le=1)
    neutral: float = Field(ge=0, le=1)


class IndependentClaimRequest(BaseModel):
    browser_only: bool = False
    browser_scores: BrowserClaimScores | None = None
    claim: str = Field(..., min_length=5, max_length=1000)
    retriever: Literal["tfidf", "bm25"] = "bm25"
    top_k: int = Field(default=5, ge=1, le=10)
    document_ids: list[int] | None = None


class IndependentClaimResponse(BaseModel):
    status: str
    message: str
    cloud_status: str
    verification_available: bool = False
    verification_status: str = "AI verification unavailable"
    claim: str
    retrieved_evidence: list[RetrievedPassageItem] = Field(default_factory=list)
    verification: VerificationItemResponse | None = None
    passage_verifications: list[VerificationItemResponse] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Colab Batch Inference Import
# ---------------------------------------------------------------------------
class BatchCandidateAnswerIn(BaseModel):
    passage_id: int
    answer: str = Field(..., min_length=1, max_length=2000)
    start: int = Field(default=0, ge=0)
    end: int = Field(default=0, ge=0)
    score: float = Field(..., ge=0.0, le=1.0)


class BatchNLIResultIn(BaseModel):
    passage_id: int
    claim: str = Field(default="", max_length=1500)
    entailment: float = Field(..., ge=0.0, le=1.0)
    contradiction: float = Field(..., ge=0.0, le=1.0)
    neutral: float = Field(..., ge=0.0, le=1.0)
    label: str = Field(default="", max_length=40)
    model_name: str = Field(default="cross-encoder/nli-deberta-v3-base", max_length=200)


class BatchAIResultsImportRequest(BaseModel):
    schema_version: str = Field(..., min_length=1, max_length=60)
    question_id: int
    question_text: str = Field(..., min_length=1, max_length=2000)
    qa_model_name: str = Field(default="bert-large-uncased-whole-word-masking-finetuned-squad", max_length=200)
    candidates: list[BatchCandidateAnswerIn] = Field(..., min_length=1, max_length=20)
    verification: BatchNLIResultIn | None = None
    processed_at: str = Field(default="", max_length=80)
    device: str = Field(default="", max_length=40)


# ---------------------------------------------------------------------------
# Evaluation Results
# ---------------------------------------------------------------------------
class EvaluationImportRequest(BaseModel):
    run_name: str = Field(..., min_length=2, max_length=180)
    dataset_name: str = Field(..., min_length=2, max_length=120)
    category: Literal["retrieval", "qa", "verification", "comparison"]
    metrics: dict[str, Any]
    confusion_matrix: dict[str, Any] | None = None
    notes: str = Field(default="", max_length=2000)
    source_filename: str = Field(default="", max_length=255)


class EvaluationResultResponse(BaseModel):
    id: int
    run_name: str
    dataset_name: str
    category: str
    metrics: dict[str, Any]
    confusion_matrix: dict[str, Any] | None
    notes: str
    source_filename: str
    created_at: datetime


# ---------------------------------------------------------------------------
# Analytics & Activity
# ---------------------------------------------------------------------------
class ActivityItemResponse(BaseModel):
    id: int
    action_type: str
    description: str
    metadata: dict[str, Any]
    created_at: datetime


class DashboardStatsResponse(BaseModel):
    total_documents: int
    total_passages: int
    total_words: int
    total_questions: int
    total_answers: int
    total_verifications: int
    total_evaluations: int
    verification_breakdown: dict[str, int]
    retriever_usage: dict[str, int]
    avg_retrieval_time_ms: dict[str, float]
    recent_questions: list[QuestionHistoryItem]
    recent_activity: list[ActivityItemResponse]
    operating_mode: str
    cloud_configured: bool
    cloud_consent: bool
