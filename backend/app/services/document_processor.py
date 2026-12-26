"""Document text extraction, preprocessing, and passage segmentation."""
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re
from typing import Tuple

from docx import Document as DocxDocument
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt"}


@dataclass
class ExtractedPassage:
    passage_index: int
    page_number: int | None
    text: str
    word_count: int
    char_start: int
    char_end: int


@dataclass
class ExtractedDocument:
    full_text: str
    word_count: int
    page_count: int | None
    passages: list[ExtractedPassage]
    preview: str


class DocumentExtractionError(ValueError):
    """Raised when a document cannot be extracted or contains no usable text."""


def clean_text(text: str) -> str:
    """Normalize whitespace while preserving paragraph breaks."""
    if not text:
        return ""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", "")
    # Collapse spaces/tabs within lines
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    # Rejoin preserving blank lines as paragraph separators
    cleaned_lines: list[str] = []
    blank_run = 0
    for line in lines:
        if not line:
            blank_run += 1
            if blank_run == 1:
                cleaned_lines.append("")
        else:
            blank_run = 0
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()


def _segment_text_chunk(
    text: str,
    page_number: int | None,
    start_index: int,
    base_offset: int,
    target_words: int = 120,
    max_words: int = 180,
    overlap_sentences: int = 1,
) -> tuple[list[ExtractedPassage], int]:
    """Segment a page or text block into coherent overlapping passages."""
    passages: list[ExtractedPassage] = []
    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    if not paragraphs:
        return passages, start_index

    # Split oversized paragraphs into sentences
    units: list[str] = []
    for para in paragraphs:
        words = para.split()
        if len(words) <= max_words:
            units.append(para)
        else:
            sentences = re.split(r"(?<=[.!?])\s+", para)
            for sent in sentences:
                sent = sent.strip()
                if not sent:
                    continue
                sent_words = sent.split()
                if len(sent_words) <= max_words:
                    units.append(sent)
                else:
                    # Hard-split very long sentence without punctuation
                    for i in range(0, len(sent_words), target_words):
                        units.append(" ".join(sent_words[i : i + target_words]))

    buffer: list[str] = []
    buffer_words = 0
    idx = start_index
    search_cursor = 0

    def flush(buf: list[str]) -> None:
        nonlocal idx, search_cursor
        chunk = " ".join(buf).strip()
        if not chunk:
            return
        pos = text.find(buf[0], search_cursor)
        if pos == -1:
            pos = search_cursor
        char_start = base_offset + pos
        char_end = char_start + len(chunk)
        search_cursor = max(search_cursor, pos + max(1, len(buf[0]) // 2))
        wc = len(chunk.split())
        if wc >= 5 or not passages:
            passages.append(
                ExtractedPassage(
                    passage_index=idx,
                    page_number=page_number,
                    text=chunk,
                    word_count=wc,
                    char_start=char_start,
                    char_end=char_end,
                )
            )
            idx += 1

    for unit in units:
        uw = len(unit.split())
        if buffer and (buffer_words + uw > max_words):
            flush(buffer)
            if overlap_sentences > 0 and len(buffer) > overlap_sentences:
                buffer = buffer[-overlap_sentences:]
                buffer_words = sum(len(u.split()) for u in buffer)
            else:
                buffer = []
                buffer_words = 0
        buffer.append(unit)
        buffer_words += uw
        if buffer_words >= target_words:
            flush(buffer)
            buffer = buffer[-overlap_sentences:] if (overlap_sentences > 0 and len(buffer) > 1) else []
            buffer_words = sum(len(u.split()) for u in buffer)

    if buffer:
        flush(buffer)

    return passages, idx


def extract_pdf(file_bytes: bytes) -> Tuple[list[tuple[int, str]], int]:
    """Extract text page-by-page from a PDF file."""
    try:
        reader = PdfReader(BytesIO(file_bytes))
    except Exception as exc:
        raise DocumentExtractionError(f"Could not parse PDF file: {exc}") from exc

    if reader.is_encrypted:
        raise DocumentExtractionError(
            "This PDF is password-protected/encrypted. Please upload an unlocked PDF."
        )

    page_count = len(reader.pages)
    if page_count == 0:
        raise DocumentExtractionError("The uploaded PDF contains no pages.")

    pages: list[tuple[int, str]] = []
    total_chars = 0
    for i, page in enumerate(reader.pages, start=1):
        try:
            raw = page.extract_text() or ""
        except Exception:
            raw = ""
        cleaned = clean_text(raw)
        if cleaned:
            pages.append((i, cleaned))
            total_chars += len(cleaned)

    if total_chars < 15:
        raise DocumentExtractionError(
            "No selectable text could be extracted from this PDF. "
            "It appears to be a scanned or image-only PDF. "
            "Please run OCR first or upload a text-based PDF/DOCX/TXT."
        )

    return pages, page_count


def extract_docx(file_bytes: bytes) -> Tuple[list[tuple[int | None, str]], int | None]:
    """Extract text from paragraphs and tables in a DOCX file."""
    try:
        doc = DocxDocument(BytesIO(file_bytes))
    except Exception as exc:
        raise DocumentExtractionError(f"Could not parse DOCX file: {exc}") from exc

    blocks: list[str] = []
    for para in doc.paragraphs:
        t = para.text.strip()
        if t:
            blocks.append(t)
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                blocks.append(row_text)

    combined = clean_text("\n\n".join(blocks))
    if not combined:
        raise DocumentExtractionError("The uploaded DOCX document contains no readable text.")

    return [(None, combined)], None


def extract_txt(file_bytes: bytes) -> Tuple[list[tuple[int | None, str]], int | None]:
    """Extract text from a TXT file trying common encodings."""
    decoded = None
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            decoded = file_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    if decoded is None:
        raise DocumentExtractionError("Could not decode TXT file encoding.")

    combined = clean_text(decoded)
    if not combined:
        raise DocumentExtractionError("The uploaded TXT file is empty or contains only whitespace.")
    return [(None, combined)], None


def process_document_bytes(filename: str, file_bytes: bytes) -> ExtractedDocument:
    """Validate, extract, preprocess, and segment an uploaded file."""
    if not file_bytes or len(file_bytes) == 0:
        raise DocumentExtractionError("The uploaded file is empty (0 bytes).")

    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise DocumentExtractionError(
            f"Unsupported file format '{ext or 'unknown'}'. Supported formats: PDF, DOCX, TXT."
        )

    if ext == ".pdf":
        chunks, page_count = extract_pdf(file_bytes)
    elif ext == ".docx":
        chunks, page_count = extract_docx(file_bytes)
    else:
        chunks, page_count = extract_txt(file_bytes)

    return _build_extracted_document(chunks, page_count)


def process_pasted_text(text: str) -> ExtractedDocument:
    """Preprocess and segment pasted raw text."""
    cleaned = clean_text(text)
    if len(cleaned) < 10:
        raise DocumentExtractionError("Pasted text is too short. Please provide at least 10 characters.")
    return _build_extracted_document([(None, cleaned)], None)


def _build_extracted_document(
    chunks: list[tuple[int | None, str]],
    page_count: int | None,
) -> ExtractedDocument:
    full_parts: list[str] = []
    all_passages: list[ExtractedPassage] = []
    passage_idx = 0
    offset = 0

    for page_num, chunk_text in chunks:
        if page_num is not None:
            full_parts.append(chunk_text)
        else:
            full_parts.append(chunk_text)
        segs, passage_idx = _segment_text_chunk(
            chunk_text,
            page_number=page_num,
            start_index=passage_idx,
            base_offset=offset,
        )
        all_passages.extend(segs)
        offset += len(chunk_text) + 2

    full_text = "\n\n".join(full_parts).strip()
    if not all_passages:
        raise DocumentExtractionError("No searchable passages could be generated from this document.")

    word_count = len(full_text.split())
    preview = full_text[:450] + ("..." if len(full_text) > 450 else "")

    return ExtractedDocument(
        full_text=full_text,
        word_count=word_count,
        page_count=page_count,
        passages=all_passages,
        preview=preview,
    )
