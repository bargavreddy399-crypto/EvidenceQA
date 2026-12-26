"""Lightweight pure-Python PDF 1.4 report generator for EvidenceQA evaluations.

Zero heavy dependencies and no compiled DLLs required — works cleanly under
Windows Application Control and Python 3.15.
"""
from datetime import datetime, timezone
import json
import re
from typing import Any


def readable_label(raw: str) -> str:
    """Convert snake_case or underscore labels into readable display titles."""
    text = str(raw or "").replace("_", " ").strip()
    text = re.sub(r"\s+", " ", text)
    if text.upper() == "INSUFFICIENT EVIDENCE":
        return "Insufficient Evidence"
    if text.upper() in ("SUPPORTED", "CONTRADICTED"):
        return text.capitalize()
    return text


def format_metric_value(value: Any) -> str:
    """Format numeric [0, 1] metrics as percentages (e.g., 0.9 -> 90.00%)."""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        if 0.0 <= float(value) <= 1.0:
            return f"{float(value) * 100:.2f}%"
        return f"{float(value):.4f}"
    return str(value)


def _pdf_escape(text: str) -> str:
    """Sanitize to latin-1 printable ASCII and escape PDF string literals."""
    safe = (
        str(text or "")
        .replace("\u2014", "-")
        .replace("\u2013", "-")
        .replace("\u2018", "'")
        .replace("\u2019", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2022", "*")
        .encode("latin-1", "replace")
        .decode("latin-1")
    )
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_line(text: str, max_chars: int = 86) -> list[str]:
    words = str(text or "").split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        if len(cur) + 1 + len(w) <= max_chars:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def generate_evaluation_pdf(runs: list[dict[str, Any]], user_email: str = "") -> bytes:
    """Build a multi-page styled PDF report summarizing imported evaluation runs."""
    # Collect styled text lines: tuple (font_key, font_size, rgb_tuple, text, indent)
    # font_key: "F1" (Helvetica) or "F2" (Helvetica-Bold)
    pages_cmds: list[list[str]] = []
    current_cmds: list[str] = []
    y = 740.0
    margin_x = 48.0
    min_y = 56.0
    page_w = 612.0

    def new_page(include_header: bool = False) -> None:
        nonlocal current_cmds, y
        if current_cmds:
            pages_cmds.append(current_cmds)
        current_cmds = []
        if include_header:
            # Navy top banner
            current_cmds.append(f"0.063 0.165 0.263 rg 0 718 {page_w} 74 re f")
            current_cmds.append(
                f"BT /F2 18 Tf 1 1 1 rg {margin_x:.1f} 758 Td ({_pdf_escape('EvidenceQA - Research Evaluation Report')}) Tj ET"
            )
            sub = "Generated " + datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            if user_email:
                sub += f"  |  Account: {user_email}"
            current_cmds.append(
                f"BT /F1 9 Tf 0.78 0.84 0.94 rg {margin_x:.1f} 736 Td ({_pdf_escape(sub)}) Tj ET"
            )
            y = 694.0
        else:
            y = 742.0

    def ensure_space(needed: float) -> None:
        if y - needed < min_y:
            new_page(include_header=False)

    def add_line(
        text: str,
        font: str = "F1",
        size: int = 10,
        color: tuple[float, float, float] = (0.12, 0.16, 0.23),
        indent: float = 0.0,
        line_gap: float = 14.0,
    ) -> None:
        nonlocal y
        ensure_space(line_gap)
        r, g, b = color
        current_cmds.append(
            f"BT /{font} {size} Tf {r:.3f} {g:.3f} {b:.3f} rg {margin_x + indent:.1f} {y:.1f} Td ({_pdf_escape(text)}) Tj ET"
        )
        y -= line_gap

    def add_rule(color: tuple[float, float, float] = (0.82, 0.86, 0.91)) -> None:
        nonlocal y
        ensure_space(12.0)
        r, g, b = color
        current_cmds.append(
            f"{r:.3f} {g:.3f} {b:.3f} RG 0.75 w {margin_x:.1f} {y + 4:.1f} m {page_w - margin_x:.1f} {y + 4:.1f} l S"
        )
        y -= 10.0

    # First page
    new_page(include_header=True)
    add_line(
        f"Total Imported Evaluation Runs: {len(runs)}",
        font="F2",
        size=11,
        color=(0.063, 0.165, 0.263),
        line_gap=16.0,
    )
    add_line(
        "All metrics are computed from real imported notebook outputs; no values are fabricated.",
        font="F1",
        size=9,
        color=(0.35, 0.42, 0.50),
        line_gap=14.0,
    )
    add_line(
        "Note: MNLI validation_matched runs evaluate 3-class NLI using EvidenceQA's label schema and are NOT actual FEVER dataset runs.",
        font="F1",
        size=8.5,
        color=(0.58, 0.32, 0.06),
        line_gap=16.0,
    )
    add_rule()

    if not runs:
        add_line("No evaluation runs have been imported yet.", font="F1", size=11, line_gap=18.0)
    else:
        for idx, run in enumerate(runs, start=1):
            ensure_space(90.0)
            title = f"{idx}. {run.get('run_name', 'Evaluation Run')}"
            add_line(title, font="F2", size=12, color=(0.31, 0.27, 0.90), line_gap=16.0)
            meta = (
                f"Dataset: {run.get('dataset_name', 'N/A')}   |   "
                f"Category: {readable_label(run.get('category', '')).upper()}   |   "
                f"Imported: {str(run.get('created_at', ''))[:19].replace('T', ' ')}"
            )
            add_line(meta, font="F1", size=9, color=(0.35, 0.42, 0.50), indent=8.0, line_gap=13.0)

            notes = str(run.get("notes") or "").strip()
            if notes:
                for ln in _wrap_line(f"Notes: {notes}", max_chars=92):
                    add_line(ln, font="F1", size=8.5, color=(0.30, 0.35, 0.42), indent=8.0, line_gap=12.0)

            metrics = run.get("metrics") or {}
            if isinstance(metrics, str):
                metrics = json.loads(metrics)
            if metrics:
                add_line("Metrics:", font="F2", size=9.5, indent=8.0, line_gap=13.0)
                for k, v in metrics.items():
                    add_line(
                        f"- {readable_label(k)}: {format_metric_value(v)}",
                        font="F1",
                        size=9.5,
                        indent=18.0,
                        line_gap=13.0,
                    )

            cm = run.get("confusion_matrix")
            if isinstance(cm, str):
                cm = json.loads(cm)
            if cm and isinstance(cm.get("labels"), list) and isinstance(cm.get("matrix"), list):
                y -= 3.0
                add_line(
                    "Confusion Matrix (Rows = True Labels, Cols = Predicted Labels):",
                    font="F2",
                    size=9.5,
                    indent=8.0,
                    line_gap=13.0,
                )
                labels = [readable_label(l) for l in cm["labels"]]
                header_str = "True \\ Pred".ljust(24) + "".join(l[:14].rjust(16) for l in labels)
                add_line(header_str, font="F2", size=8, indent=14.0, line_gap=12.0)
                for ri, row_vals in enumerate(cm["matrix"]):
                    r_lbl = labels[ri] if ri < len(labels) else f"Row {ri}"
                    row_total = sum(row_vals) or 1
                    line_str = r_lbl[:22].ljust(24) + "".join(
                        f"{val} ({(val / row_total) * 100:.1f}%)".rjust(16) for val in row_vals
                    )
                    add_line(line_str, font="F1", size=8, indent=14.0, line_gap=12.0)

            y -= 6.0
            add_rule()

    if current_cmds:
        pages_cmds.append(current_cmds)

    # Assemble valid PDF 1.4 object table
    # Object 1: Catalog, Object 2: Pages, Object 3: Helvetica, Object 4: Helvetica-Bold
    objects: list[bytes] = []
    num_pages = len(pages_cmds)
    page_obj_ids = [5 + i * 2 for i in range(num_pages)]
    kids_str = " ".join(f"{pid} 0 R" for pid in page_obj_ids)

    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {num_pages} >>\nendobj\n".encode("latin-1"))
    objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    objects.append(b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

    for i, cmds in enumerate(pages_cmds):
        p_id = 5 + i * 2
        c_id = p_id + 1
        footer = f"BT /F1 8 Tf 0.48 0.55 0.64 rg {margin_x:.1f} 28 Td ({_pdf_escape(f'EvidenceQA Research Report - Page {i + 1} of {num_pages}')}) Tj ET"
        stream_bytes = ("\n".join(cmds + [footer])).encode("latin-1", "replace")
        objects.append(
            f"{p_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {c_id} 0 R >>\nendobj\n".encode("latin-1")
        )
        objects.append(
            f"{c_id} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"\nendstream\nendobj\n"
        )

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(out)
