"""Datasets Management, Provenance, Reports, Notifications, Settings & Audit Logs endpoints."""
from pathlib import Path
from typing import Any, Dict, List, Optional
import json
import tempfile
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.bengaluru import DATA_CLASSIFICATIONS, LOCATION_LABEL
from app.core.config import settings
from app.core.deps import get_current_user, record_audit, require_roles
from app.database.session import get_db
from app.models import (
    ApplicationSetting,
    AuditLog,
    Dataset,
    DatasetImportHistory,
    Notification,
    Report,
    User,
)
from app.services.dataset_ingestion import inspect_and_import_dataset
from app.services.report_generator import REPORT_TYPES, generate_report_file

router = APIRouter(tags=["Data, Reports & Settings"])


class ReportGenerateRequest(BaseModel):
    report_type: str = Field(..., description="One of supported report types")
    export_format: str = Field(default="pdf", description="pdf | xlsx | csv")
    title: Optional[str] = ""
    zone: Optional[str] = "All"
    neighbourhood_ids: Optional[List[int]] = None


class SettingUpdateRequest(BaseModel):
    value: Dict[str, Any]
    description: Optional[str] = None


# ---------------------------------------------------------------------------
# DATASETS & PROVENANCE
# ---------------------------------------------------------------------------
@router.post("/datasets/upload")
async def upload_dataset(
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(...),
    category: str = Form(default="competitors"),
    data_classification: str = Form(default="USER-UPLOADED DATA"),
    source_name: str = Form(default="User Upload"),
    dataset_vintage: str = Form(default="2026"),
    licence: Optional[str] = Form(default="User-provided"),
    description: Optional[str] = Form(default=""),
    column_mapping_json: Optional[str] = Form(default=None),
    preview_only: bool = Form(default=False),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator", "Analyst")),
):
    if data_classification not in DATA_CLASSIFICATIONS:
        raise HTTPException(status_code=400, detail=f"Invalid classification. Allowed: {DATA_CLASSIFICATIONS}")
    contents = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(contents) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB upload limit.")

    cmap = None
    if column_mapping_json:
        try:
            cmap = json.loads(column_mapping_json)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="column_mapping_json must be valid JSON.")

    suffix = Path(file.filename or "upload.csv").suffix.lower()
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(contents)
        tmp_path = Path(tmp.name)

    try:
        res = inspect_and_import_dataset(
            db=db,
            file_path=tmp_path,
            original_filename=file.filename or f"upload{suffix}",
            name=name.strip(),
            category=category,
            data_classification=data_classification,
            source_name=source_name.strip(),
            dataset_vintage=dataset_vintage.strip(),
            licence=licence,
            description=description,
            column_mapping=cmap,
            uploaded_by=user.id,
            commit_records=not preview_only,
        )
        if not preview_only:
            record_audit(db, "dataset.upload", user=user, resource_type="dataset", resource_id=res.get("dataset_id"), details={"name": name, "rows": res["validation_summary"]["total_rows"]}, request=request)
            db.add(Notification(
                title=f"Dataset Imported: {name}",
                message=f"Accepted {res['validation_summary']['valid_rows']} of {res['validation_summary']['total_rows']} rows (outside Bengaluru rejected: {res['validation_summary']['outside_bengaluru_rejected']}).",
                severity="success" if res["validation_summary"]["outside_bengaluru_rejected"] == 0 else "warning",
                category="ingestion",
                link_path="/datasets",
            ))
            db.commit()
        return res
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Dataset processing failed: {str(e)}")
    finally:
        tmp_path.unlink(missing_ok=True)


@router.get("/datasets")
def list_datasets(
    category: Optional[str] = Query(default=None),
    system_only: Optional[bool] = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(Dataset).filter(Dataset.status != "deleted")
    if category and category != "All":
        q = q.filter(Dataset.category == category)
    if system_only is not None:
        q = q.filter(Dataset.is_system_dataset.is_(system_only))
    rows = q.order_by(Dataset.is_system_dataset.desc(), Dataset.updated_at.desc()).all()
    logs_rows = db.query(DatasetImportHistory).order_by(DatasetImportHistory.created_at.desc()).limit(40).all()
    return {
        "location_label": LOCATION_LABEL,
        "items": [
            {
                "id": d.id, "name": d.name, "description": d.description, "file_name": d.file_name,
                "file_format": d.file_format, "category": d.category, "data_classification": d.data_classification,
                "source_name": d.source_name, "source_url": d.source_url, "dataset_vintage": d.dataset_vintage,
                "licence": d.licence, "geographical_coverage": d.geographical_coverage, "crs": d.crs,
                "record_count": d.record_count, "valid_record_count": d.valid_record_count,
                "rejected_record_count": d.rejected_record_count, "quality_score": d.quality_score,
                "validation_summary": d.validation_summary, "processing_method": d.processing_method,
                "limitations": d.limitations, "is_system_dataset": d.is_system_dataset, "status": d.status,
                "collected_at": d.collected_at.isoformat() if d.collected_at else None,
                "updated_at": d.updated_at.isoformat() if d.updated_at else None,
            }
            for d in rows
        ],
        "import_logs": [
            {
                "id": l.id, "dataset_id": l.dataset_id, "action": l.action, "status": l.status,
                "rows_processed": l.rows_processed, "rows_accepted": l.rows_accepted, "rows_rejected": l.rows_rejected,
                "duplicates_found": l.duplicates_found, "missing_values_found": l.missing_values_found,
                "invalid_geometries_found": l.invalid_geometries_found,
                "outside_bengaluru_rejected": l.outside_bengaluru_rejected,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in logs_rows
        ],
    }


@router.get("/datasets/{dataset_id}")
def get_dataset(dataset_id: int, db: Session = Depends(get_db)):
    d = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.status != "deleted").first()
    if not d:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    logs = db.query(DatasetImportHistory).filter_by(dataset_id=d.id).order_by(DatasetImportHistory.created_at.desc()).all()
    return {
        "id": d.id, "name": d.name, "description": d.description, "file_name": d.file_name,
        "file_format": d.file_format, "category": d.category, "data_classification": d.data_classification,
        "source_name": d.source_name, "source_url": d.source_url, "dataset_vintage": d.dataset_vintage,
        "licence": d.licence, "geographical_coverage": d.geographical_coverage, "crs": d.crs,
        "record_count": d.record_count, "valid_record_count": d.valid_record_count,
        "rejected_record_count": d.rejected_record_count, "quality_score": d.quality_score,
        "validation_summary": d.validation_summary, "column_mapping": d.column_mapping,
        "processing_method": d.processing_method, "limitations": d.limitations,
        "is_system_dataset": d.is_system_dataset, "status": d.status,
        "logs": [
            {"id": l.id, "action": l.action, "status": l.status, "rows_processed": l.rows_processed,
             "rows_accepted": l.rows_accepted, "outside_bengaluru_rejected": l.outside_bengaluru_rejected,
             "created_at": l.created_at.isoformat() if l.created_at else None}
            for l in logs
        ],
    }


@router.delete("/datasets/{dataset_id}")
def delete_dataset(dataset_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(require_roles("Administrator", "Analyst"))):
    d = db.query(Dataset).filter_by(id=dataset_id).first()
    if not d:
        raise HTTPException(status_code=404, detail="Dataset not found.")
    if d.is_system_dataset:
        raise HTTPException(status_code=400, detail="System baseline Bengaluru datasets cannot be deleted.")
    d.status = "deleted"
    db.add(DatasetImportHistory(dataset_id=d.id, action="deleted", status="success", performed_by=user.id))
    db.commit()
    record_audit(db, "dataset.delete", user=user, resource_type="dataset", resource_id=d.id, request=request)
    return {"status": "deleted", "id": dataset_id}


# ---------------------------------------------------------------------------
# REPORTS & EXPORTS
# ---------------------------------------------------------------------------
@router.get("/reports/types")
def get_report_types():
    return {"types": [{"key": k, "label": v} for k, v in REPORT_TYPES.items()], "formats": ["pdf", "xlsx", "csv"]}


@router.post("/reports/generate")
def generate_report(
    payload: ReportGenerateRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.report_type not in REPORT_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid report_type. Choose from: {list(REPORT_TYPES.keys())}")
    rep = generate_report_file(
        db=db,
        report_type=payload.report_type,
        export_format=payload.export_format,
        custom_title=payload.title or "",
        parameters={"zone": payload.zone, "neighbourhood_ids": payload.neighbourhood_ids or []},
        user_id=user.id,
    )
    record_audit(db, "report.generate", user=user, resource_type="report", resource_id=rep.id, details={"format": rep.export_format, "type": rep.report_type}, request=request)
    return {
        "id": rep.id, "title": rep.title, "report_type": rep.report_type,
        "export_format": rep.export_format, "file_size_bytes": rep.file_size_bytes,
        "summary": rep.summary, "download_url": f"/api/reports/{rep.id}/download",
        "created_at": rep.created_at.isoformat() if rep.created_at else None,
    }


@router.get("/reports")
def list_reports(db: Session = Depends(get_db)):
    rows = db.query(Report).order_by(Report.created_at.desc()).limit(60).all()
    return {
        "items": [
            {
                "id": r.id, "title": r.title, "report_type": r.report_type,
                "report_label": REPORT_TYPES.get(r.report_type, r.report_type),
                "export_format": r.export_format, "file_size_bytes": r.file_size_bytes,
                "summary": r.summary, "download_url": f"/api/reports/{r.id}/download",
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]
    }


@router.get("/reports/{report_id}/download")
def download_report(report_id: int, db: Session = Depends(get_db)):
    r = db.query(Report).filter_by(id=report_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="Report not found.")
    fp = Path(r.file_path)
    if not fp.exists():
        raise HTTPException(status_code=404, detail="Report file missing on disk.")
    media_map = {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "csv": "text/csv",
    }
    return FileResponse(path=str(fp), filename=fp.name, media_type=media_map.get(r.export_format, "application/octet-stream"))


# ---------------------------------------------------------------------------
# NOTIFICATIONS, SETTINGS & AUDIT LOGS
# ---------------------------------------------------------------------------
@router.get("/notifications")
def list_notifications(db: Session = Depends(get_db)):
    rows = db.query(Notification).order_by(Notification.created_at.desc()).limit(30).all()
    unread = sum(1 for r in rows if not r.is_read)
    return {
        "unread_count": unread,
        "items": [
            {"id": n.id, "title": n.title, "message": n.message, "severity": n.severity,
             "category": n.category, "is_read": n.is_read, "link_path": n.link_path,
             "created_at": n.created_at.isoformat() if n.created_at else None}
            for n in rows
        ],
    }


@router.patch("/notifications/{notification_id}/read")
def mark_notification_read(notification_id: int, db: Session = Depends(get_db)):
    n = db.query(Notification).filter_by(id=notification_id).first()
    if n:
        n.is_read = True
        db.commit()
    return {"status": "ok"}


@router.get("/settings")
def get_settings(db: Session = Depends(get_db)):
    rows = db.query(ApplicationSetting).all()
    return {
        "runtime": {
            "database_engine": "PostgreSQL + PostGIS" if settings.is_postgres else "SQLite + Shapely Spatial Fallback (Local Dev)",
            "supported_city": LOCATION_LABEL,
            "default_center": [settings.DEFAULT_MAP_LAT, settings.DEFAULT_MAP_LON],
            "default_zoom": settings.DEFAULT_MAP_ZOOM,
        },
        "settings": {r.key: {"value": r.value, "description": r.description, "updated_at": r.updated_at.isoformat() if r.updated_at else None} for r in rows},
    }


@router.put("/settings/{key}")
def update_setting(
    key: str,
    payload: SettingUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("Administrator")),
):
    row = db.query(ApplicationSetting).filter_by(key=key).first()
    if row:
        row.value = payload.value
        if payload.description:
            row.description = payload.description
        row.updated_by = user.id
    else:
        row = ApplicationSetting(key=key, value=payload.value, description=payload.description, updated_by=user.id)
        db.add(row)
    db.commit()
    record_audit(db, "setting.update", user=user, resource_type="setting", resource_id=key, details=payload.value, request=request)
    return {"key": key, "value": row.value}


@router.get("/audit-logs")
def get_audit_logs(db: Session = Depends(get_db), user: User = Depends(require_roles("Administrator", "Analyst"))):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(50).all()
    return {
        "items": [
            {"id": a.id, "user_email": a.user_email, "action": a.action, "resource_type": a.resource_type,
             "resource_id": a.resource_id, "details": a.details, "created_at": a.created_at.isoformat() if a.created_at else None}
            for a in rows
        ]
    }
