"""Normalized SQLAlchemy ORM models for EvidenceQA (10 tables)."""
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(40), default="student", nullable=False)
    institution: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    bio: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    settings: Mapped["UserSetting"] = relationship(
        "UserSetting", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    documents: Mapped[list["Document"]] = relationship(
        "Document", back_populates="user", cascade="all, delete-orphan"
    )
    questions: Mapped[list["Question"]] = relationship(
        "Question", back_populates="user", cascade="all, delete-orphan"
    )
    verifications: Mapped[list["VerificationResult"]] = relationship(
        "VerificationResult", back_populates="user", cascade="all, delete-orphan"
    )
    evaluations: Mapped[list["EvaluationResult"]] = relationship(
        "EvaluationResult", back_populates="user", cascade="all, delete-orphan"
    )
    activities: Mapped[list["ActivityHistory"]] = relationship(
        "ActivityHistory", back_populates="user", cascade="all, delete-orphan"
    )


class UserSetting(Base):
    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    operating_mode: Mapped[str] = mapped_column(String(20), default="lightweight", nullable=False)
    cloud_ai_consent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    cloud_base_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    cloud_api_key: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    default_retriever: Mapped[str] = mapped_column(String(20), default="bm25", nullable=False)
    top_k: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    entailment_threshold: Mapped[float] = mapped_column(Float, default=0.60, nullable=False)
    contradiction_threshold: Mapped[float] = mapped_column(Float, default=0.60, nullable=False)
    min_margin: Mapped[float] = mapped_column(Float, default=0.10, nullable=False)
    theme: Mapped[str] = mapped_column(String(10), default="light", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="settings")


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)  # pdf, docx, txt, text
    stored_path: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    passage_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    content_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    content_preview: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="documents")
    passages: Mapped[list["Passage"]] = relationship(
        "Passage", back_populates="document", cascade="all, delete-orphan", order_by="Passage.passage_index"
    )
    retrieval_results: Mapped[list["RetrievalResult"]] = relationship(
        "RetrievalResult", back_populates="document", cascade="all, delete-orphan"
    )


class Passage(Base):
    __tablename__ = "passages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    passage_index: Mapped[int] = mapped_column(Integer, nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    word_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    char_start: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    char_end: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    document: Mapped["Document"] = relationship("Document", back_populates="passages")
    retrieval_results: Mapped[list["RetrievalResult"]] = relationship(
        "RetrievalResult", back_populates="passage", cascade="all, delete-orphan"
    )


class Question(Base):
    __tablename__ = "questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    retriever_used: Mapped[str] = mapped_column(String(20), default="bm25", nullable=False)  # tfidf, bm25, both
    mode_used: Mapped[str] = mapped_column(String(20), default="lightweight", nullable=False)  # lightweight, cloud
    top_k: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    execution_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    document_ids_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="completed", nullable=False)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="questions")
    retrieval_results: Mapped[list["RetrievalResult"]] = relationship(
        "RetrievalResult", back_populates="question", cascade="all, delete-orphan", order_by="RetrievalResult.rank_position"
    )
    answers: Mapped[list["Answer"]] = relationship(
        "Answer", back_populates="question", cascade="all, delete-orphan"
    )
    verifications: Mapped[list["VerificationResult"]] = relationship(
        "VerificationResult", back_populates="question", cascade="all, delete-orphan"
    )


class RetrievalResult(Base):
    __tablename__ = "retrieval_results"
    __table_args__ = (
        Index("ix_retrieval_question_algo_rank", "question_id", "algorithm", "rank_position"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), index=True, nullable=False)
    passage_id: Mapped[int] = mapped_column(ForeignKey("passages.id", ondelete="CASCADE"), nullable=False)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(20), nullable=False)  # tfidf or bm25
    rank_position: Mapped[int] = mapped_column(Integer, nullable=False)
    score: Mapped[float] = mapped_column(Float, nullable=False)
    matched_terms_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    execution_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    question: Mapped["Question"] = relationship("Question", back_populates="retrieval_results")
    passage: Mapped["Passage"] = relationship("Passage", back_populates="retrieval_results")
    document: Mapped["Document"] = relationship("Document", back_populates="retrieval_results")


class Answer(Base):
    __tablename__ = "answers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), index=True, nullable=False)
    passage_id: Mapped[int | None] = mapped_column(ForeignKey("passages.id", ondelete="SET NULL"), nullable=True)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    start_char: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    end_char: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    model_name: Mapped[str] = mapped_column(String(160), nullable=False)
    model_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    is_best: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_document_title: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    question: Mapped["Question"] = relationship("Question", back_populates="answers")


class VerificationResult(Base):
    __tablename__ = "verification_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    question_id: Mapped[int | None] = mapped_column(ForeignKey("questions.id", ondelete="CASCADE"), nullable=True)
    answer_id: Mapped[int | None] = mapped_column(ForeignKey("answers.id", ondelete="SET NULL"), nullable=True)
    passage_id: Mapped[int | None] = mapped_column(ForeignKey("passages.id", ondelete="SET NULL"), nullable=True)
    is_independent_claim: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_document_title: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    page_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    label: Mapped[str] = mapped_column(String(30), nullable=False)  # SUPPORTED, CONTRADICTED, INSUFFICIENT_EVIDENCE
    entailment_prob: Mapped[float] = mapped_column(Float, nullable=False)
    contradiction_prob: Mapped[float] = mapped_column(Float, nullable=False)
    neutral_prob: Mapped[float] = mapped_column(Float, nullable=False)
    entailment_threshold: Mapped[float] = mapped_column(Float, default=0.60, nullable=False)
    contradiction_threshold: Mapped[float] = mapped_column(Float, default=0.60, nullable=False)
    min_margin: Mapped[float] = mapped_column(Float, default=0.10, nullable=False)
    model_name: Mapped[str] = mapped_column(String(160), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="verifications")
    question: Mapped["Question | None"] = relationship("Question", back_populates="verifications")


class EvaluationResult(Base):
    __tablename__ = "evaluation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    run_name: Mapped[str] = mapped_column(String(180), nullable=False)
    dataset_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)  # retrieval, qa, verification, comparison
    metrics_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    confusion_matrix_json: Mapped[str] = mapped_column(Text, default="null", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    source_filename: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="evaluations")


class ActivityHistory(Base):
    __tablename__ = "activity_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    action_type: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="activities")
