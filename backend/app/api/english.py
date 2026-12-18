import random

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import get_db
from app.models.models import EnglishItem, Grade
from app.schemas.english import EnglishGenerateRequest, EnglishPrintRequest
from app.services.english_pdf_service import render_english_pdf
from app.services.pdf_service import save_temporary_pdf

router = APIRouter(prefix="/api/v1/english", tags=["english"])


def _item_payload(item: EnglishItem) -> dict:
    return {
        "id": item.id,
        "item_type": item.item_type,
        "english_text": item.english_text,
        "chinese_meaning": item.chinese_meaning,
        "phonetic": item.phonetic,
        "part_of_speech": item.part_of_speech,
    }


@router.post("/generate")
def generate_english_practice(request: EnglishGenerateRequest, db: Session = Depends(get_db)):
    grade = db.query(Grade).filter_by(grade_number=request.grade).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置，请先初始化年级字典")

    available = (
        db.query(EnglishItem)
        .filter_by(status="published", grade_id=grade.id, item_type=request.item_type)
        .order_by(EnglishItem.id)
        .all()
    )
    selected = random.sample(available, min(request.count, len(available)))
    return {
        "grade": request.grade,
        "item_type": request.item_type,
        "requested_count": request.count,
        "total_available": len(available),
        "items": [_item_payload(item) for item in selected],
    }


@router.post("/prints")
def create_english_print(
    request: EnglishPrintRequest,
    http_request: Request,
    db: Session = Depends(get_db),
):
    grade = db.query(Grade).filter_by(grade_number=request.grade).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置，请先初始化年级字典")

    published_items = (
        db.query(EnglishItem)
        .filter_by(status="published", grade_id=grade.id)
        .order_by(EnglishItem.id)
        .all()
    )
    items_by_id = {item.id: item for item in published_items}
    if any(item_id not in items_by_id for item_id in request.item_ids):
        raise HTTPException(status_code=404, detail="部分练习资料不存在或已下架，请重新生成")

    items = [_item_payload(items_by_id[item_id]) for item_id in request.item_ids]
    pdf_bytes = render_english_pdf(
        items,
        grade=grade.display_name,
        include_answer_sheet=request.include_answer_sheet,
    )
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)
    return {
        "id": print_id,
        "status": "completed",
        "download_url": f"/api/v1/prints/{print_id}",
        "expires_minutes": settings.pdf_expire_minutes,
    }
