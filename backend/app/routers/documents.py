"""Document upload, pasted text ingestion, search, preview, and deletion routes."""
from pathlib import Path
import re
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Document, Passage, User
from ..schemas import (
    DocumentDetailResponse,
    DocumentResponse,
    MultiUploadItemResult,
    MultiUploadResponse,
    PassageResponse,
    PastedTextUploadRequest,
)
from ..services.activity import log_activity
from ..services.document_processor import (
    DocumentExtractionError,
    process_document_bytes,
    process_pasted_text,
)

router = APIRouter(prefix="/api/documents", tags=["Documents"])


def _safe_filename(original: str) -> str:
    base = Path(original).name
    return re.sub(r"[^a-zA-Z0-9._-]", "_", base)[:120] or "document"


def _store_document(
    db: Session,
    user: User,
    title: str,
    original_filename: str,
    file_type: str,
    file_size_bytes: int,
    extracted,
    stored_path: str = "",
) -> Document:
    doc = Document(
        user_id=user.id,
        title=title[:255],
        original_filename=original_filename[:255],
        file_type=file_type,
        stored_path=stored_path,
        file_size_bytes=file_size_bytes,
        word_count=extracted.word_count,
        page_count=extracted.page_count,
        passage_count=len(extracted.passages),
        content_text=extracted.full_text,
        content_preview=extracted.preview,
    )
    db.add(doc)
    db.flush()

    for p in extracted.passages:
        db.add(
            Passage(
                document_id=doc.id,
                user_id=user.id,
                passage_index=p.passage_index,
                page_number=p.page_number,
                text=p.text,
                word_count=p.word_count,
                char_start=p.char_start,
                char_end=p.char_end,
            )
        )

    db.commit()
    db.refresh(doc)
    return doc


@router.post("/upload", response_model=MultiUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_documents(
    files: list[UploadFile] = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if not files:
        raise HTTPException(status_code=400, detail="Please attach at least one file.")

    results: list[MultiUploadItemResult] = []
    uploaded_count = 0
    failed_count = 0

    user_upload_dir = settings.upload_path / f"user_{current_user.id}"
    user_upload_dir.mkdir(parents=True, exist_ok=True)

    for upload in files:
        filename = upload.filename or "untitled"
        try:
            content = await upload.read()
            if len(content) > settings.max_upload_size_bytes:
                raise DocumentExtractionError(
                    f"File exceeds the {settings.max_upload_size_mb} MB maximum size limit."
                )

            extracted = process_document_bytes(filename, content)
            ext = Path(filename).suffix.lower().lstrip(".")
            stored_name = f"{uuid.uuid4().hex}_{_safe_filename(filename)}"
            stored_file = user_upload_dir / stored_name
            stored_file.write_bytes(content)

            title = Path(filename).stem.replace("_", " ").replace("-", " ").strip() or filename
            doc = _store_document(
                db=db,
                user=current_user,
                title=title,
                original_filename=filename,
                file_type=ext,
                file_size_bytes=len(content),
                extracted=extracted,
                stored_path=str(stored_file),
            )
            log_activity(
                db,
                current_user.id,
                "document_upload",
                f"Uploaded '{doc.title}' ({doc.file_type.upper()}, {doc.passage_count} passages)",
                {"document_id": doc.id, "word_count": doc.word_count},
            )
            results.append(
                MultiUploadItemResult(
                    filename=filename,
                    success=True,
                    document=DocumentResponse.model_validate(doc),
                )
            )
            uploaded_count += 1
        except DocumentExtractionError as exc:
            results.append(MultiUploadItemResult(filename=filename, success=False, error=str(exc)))
            failed_count += 1
        except Exception as exc:
            results.append(
                MultiUploadItemResult(
                    filename=filename,
                    success=False,
                    error=f"Unexpected error processing file: {exc}",
                )
            )
            failed_count += 1

    return MultiUploadResponse(uploaded=uploaded_count, failed=failed_count, results=results)


@router.post("/text", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_pasted_text(
    payload: PastedTextUploadRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    encoded = payload.text.encode("utf-8")
    if len(encoded) > settings.max_upload_size_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"Pasted text exceeds {settings.max_upload_size_mb} MB limit.",
        )

    try:
        extracted = process_pasted_text(payload.text)
    except DocumentExtractionError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    doc = _store_document(
        db=db,
        user=current_user,
        title=payload.title.strip(),
        original_filename=f"{_safe_filename(payload.title.strip())}.txt",
        file_type="text",
        file_size_bytes=len(encoded),
        extracted=extracted,
        stored_path="",
    )
    log_activity(
        db,
        current_user.id,
        "document_paste",
        f"Added pasted text document '{doc.title}' ({doc.passage_count} passages)",
        {"document_id": doc.id, "word_count": doc.word_count},
    )
    return DocumentResponse.model_validate(doc)


@router.get("", response_model=list[DocumentResponse])
def list_documents(
    q: str = Query(default="", max_length=200),
    file_type: str = Query(default="", max_length=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Document).filter(Document.user_id == current_user.id)
    if file_type.strip():
        query = query.filter(Document.file_type == file_type.strip().lower())
    docs = query.order_by(Document.created_at.desc()).all()

    term = q.strip().lower()
    if term:
        docs = [
            d
            for d in docs
            if term in d.title.lower()
            or term in d.original_filename.lower()
            or term in d.content_text.lower()
        ]
    return [DocumentResponse.model_validate(d) for d in docs]


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    return DocumentDetailResponse(
        **DocumentResponse.model_validate(doc).model_dump(),
        content_text=doc.content_text,
        passages=[PassageResponse.model_validate(p) for p in doc.passages],
    )


@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = (
        db.query(Document)
        .filter(Document.id == document_id, Document.user_id == current_user.id)
        .first()
    )
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    title = doc.title
    stored_path = doc.stored_path
    db.delete(doc)
    db.commit()

    if stored_path:
        try:
            p = Path(stored_path)
            if p.exists() and p.is_file():
                p.unlink()
        except OSError:
            pass

    log_activity(db, current_user.id, "document_delete", f"Deleted document '{title}'")
    return {"message": f"Document '{title}' deleted successfully."}
