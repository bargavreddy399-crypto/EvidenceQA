"""Research evaluation import, listing, deletion, and CSV/JSON export routes."""
import csv
from io import StringIO
import json

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import EvaluationResult, User
from ..schemas import EvaluationImportRequest, EvaluationResultResponse
from ..services.activity import log_activity
from ..services.pdf_report import format_metric_value, generate_evaluation_pdf, readable_label

router = APIRouter(prefix="/api/evaluation", tags=["Research Evaluation"])


def _to_response(row: EvaluationResult) -> EvaluationResultResponse:
    return EvaluationResultResponse(
        id=row.id,
        run_name=row.run_name,
        dataset_name=row.dataset_name,
        category=row.category,
        metrics=json.loads(row.metrics_json or "{}"),
        confusion_matrix=json.loads(row.confusion_matrix_json or "null"),
        notes=row.notes,
        source_filename=row.source_filename,
        created_at=row.created_at,
    )


@router.get("", response_model=list[EvaluationResultResponse])
def list_evaluations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(EvaluationResult)
        .filter(EvaluationResult.user_id == current_user.id)
        .order_by(EvaluationResult.created_at.desc())
        .all()
    )
    return [_to_response(r) for r in rows]


@router.post("/import", response_model=EvaluationResultResponse, status_code=status.HTTP_201_CREATED)
def import_evaluation(
    payload: EvaluationImportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = EvaluationResult(
        user_id=current_user.id,
        run_name=payload.run_name.strip(),
        dataset_name=payload.dataset_name.strip(),
        category=payload.category,
        metrics_json=json.dumps(payload.metrics),
        confusion_matrix_json=json.dumps(payload.confusion_matrix),
        notes=payload.notes.strip(),
        source_filename=payload.source_filename.strip(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    log_activity(
        db,
        current_user.id,
        "evaluation_import",
        f"Imported evaluation '{row.run_name}' ({row.dataset_name} / {row.category})",
    )
    return _to_response(row)


@router.get("/export/json")
def export_evaluations_json(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(EvaluationResult)
        .filter(EvaluationResult.user_id == current_user.id)
        .order_by(EvaluationResult.created_at.desc())
        .all()
    )
    data = [_to_response(r).model_dump(mode="json") for r in rows]
    return Response(
        content=json.dumps(data, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="evidenceqa_evaluations.json"'},
    )


@router.get("/export/csv")
def export_evaluations_csv(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(EvaluationResult)
        .filter(EvaluationResult.user_id == current_user.id)
        .order_by(EvaluationResult.created_at.desc())
        .all()
    )
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "run_name",
            "dataset_name",
            "category",
            "metric_key",
            "metric_label",
            "metric_value",
            "metric_percent",
            "notes",
            "created_at",
        ]
    )

    for row in rows:
        metrics = json.loads(row.metrics_json or "{}")
        if not metrics:
            writer.writerow(
                [row.id, row.run_name, row.dataset_name, row.category, "", "", "", "", row.notes, row.created_at.isoformat()]
            )
        else:
            for k, v in metrics.items():
                val_str = json.dumps(v) if isinstance(v, (dict, list)) else str(v)
                pct_str = format_metric_value(v) if isinstance(v, (int, float)) else ""
                writer.writerow(
                    [
                        row.id,
                        row.run_name,
                        row.dataset_name,
                        row.category,
                        k,
                        readable_label(k),
                        val_str,
                        pct_str,
                        row.notes,
                        row.created_at.isoformat(),
                    ]
                )

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="evidenceqa_evaluations.csv"'},
    )


@router.get("/export/pdf")
def export_evaluations_pdf(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(EvaluationResult)
        .filter(EvaluationResult.user_id == current_user.id)
        .order_by(EvaluationResult.created_at.desc())
        .all()
    )
    data = [_to_response(r).model_dump(mode="json") for r in rows]
    pdf_bytes = generate_evaluation_pdf(data, user_email=current_user.email)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="evidenceqa_research_report.pdf"'},
    )


@router.delete("/{evaluation_id}")
def delete_evaluation(
    evaluation_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(EvaluationResult)
        .filter(EvaluationResult.id == evaluation_id, EvaluationResult.user_id == current_user.id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Evaluation record not found.")
    db.delete(row)
    db.commit()
    return {"message": "Evaluation run deleted."}
