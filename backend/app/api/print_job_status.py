from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import get_db
from app.models.models import PrintJob

router = APIRouter(prefix="/api/v1/mini/print-jobs", tags=["mini-print-status"])


@router.get("/{print_id}")
def get_mini_print_job(print_id: str, db: Session = Depends(get_db)):
    job = db.query(PrintJob).filter_by(pdf_storage_key=print_id).first()
    if job is None:
        raise HTTPException(status_code=404, detail="打印任务不存在")
    if job.status == "completed" and job.expires_at and job.expires_at < datetime.now(timezone.utc):
        job.status = "expired"
        db.commit()
    if job.status == "expired":
        raise HTTPException(status_code=410, detail="打印文件已过期，请重新生成")
    return {
        "id": print_id,
        "status": job.status,
        "template_code": job.template_code,
        "expires_minutes": settings.pdf_expire_minutes,
    }
