"""Document upload, PDF/DOCX/TXT extraction, empty files, scanned PDFs, and deletion tests."""
from io import BytesIO

from docx import Document as DocxDocument
from pypdf import PdfWriter

from conftest import register_and_login


def _make_docx_bytes(text: str) -> bytes:
    buf = BytesIO()
    doc = DocxDocument()
    doc.add_paragraph(text)
    doc.save(buf)
    return buf.getvalue()


def _make_blank_pdf_bytes() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _make_text_pdf_bytes(text: str) -> bytes:
    """Create a minimal valid 1-page PDF with real selectable Helvetica text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /MediaBox [0 0 612 792] /Contents 5 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(out)


def test_upload_txt_docx_pdf_and_delete(client):
    h, _ = register_and_login(client, "docs@example.com")

    txt_content = b"Information retrieval matches user queries against indexed passages using lexical scoring methods like BM25 and TF-IDF."
    docx_bytes = _make_docx_bytes(
        "BERT is a bidirectional Transformer encoder pretrained on masked language modeling and fine-tuned on SQuAD for extractive question answering."
    )
    pdf_bytes = _make_text_pdf_bytes(
        "Natural Language Inference classifies premise and hypothesis pairs into entailment contradiction or neutral."
    )

    res = client.post(
        "/api/documents/upload",
        headers=h,
        files=[
            ("files", ("notes.txt", txt_content, "text/plain")),
            ("files", ("bert.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
            ("files", ("nli.pdf", pdf_bytes, "application/pdf")),
        ],
    )
    assert res.status_code == 201, res.text
    report = res.json()
    assert report["uploaded"] == 3
    assert report["failed"] == 0

    docs = client.get("/api/documents", headers=h).json()
    assert len(docs) == 3

    # Search filter
    found = client.get("/api/documents?q=bidirectional", headers=h).json()
    assert len(found) == 1
    assert found[0]["file_type"] == "docx"

    # Detail preview includes passages
    detail = client.get(f"/api/documents/{found[0]['id']}", headers=h).json()
    assert len(detail["passages"]) >= 1

    # PDF page count tracked
    pdf_doc = next(d for d in docs if d["file_type"] == "pdf")
    assert pdf_doc["page_count"] == 1

    # Delete removes document
    del_res = client.delete(f"/api/documents/{pdf_doc['id']}", headers=h)
    assert del_res.status_code == 200
    assert len(client.get("/api/documents", headers=h).json()) == 2


def test_empty_and_scanned_pdf_rejected_with_clear_error(client):
    h, _ = register_and_login(client, "bad@example.com")

    empty_txt = b"   \n\t  "
    blank_pdf = _make_blank_pdf_bytes()
    unsupported = b"binary"

    res = client.post(
        "/api/documents/upload",
        headers=h,
        files=[
            ("files", ("empty.txt", empty_txt, "text/plain")),
            ("files", ("scanned.pdf", blank_pdf, "application/pdf")),
            ("files", ("image.png", unsupported, "image/png")),
        ],
    )
    assert res.status_code == 201
    report = res.json()
    assert report["uploaded"] == 0
    assert report["failed"] == 3
    errors = {r["filename"]: r["error"] for r in report["results"]}
    assert "empty" in errors["empty.txt"].lower()
    assert "scanned" in errors["scanned.pdf"].lower() or "no selectable text" in errors["scanned.pdf"].lower()
    assert "unsupported" in errors["image.png"].lower()
