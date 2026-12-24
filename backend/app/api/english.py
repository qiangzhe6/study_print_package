from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db import get_db
from app.models.models import EnglishItem, Grade, PrintJob
from app.schemas.english import EnglishGenerateRequest, EnglishPrintRequest
from app.services.english_pdf_service import render_english_pdf
from app.services.pdf_service import save_temporary_pdf
from app.services.user_tracking import resolve_user

router = APIRouter(prefix="/api/v1/english", tags=["english"])


def _item_payload(item: EnglishItem) -> dict:
    return {
        "id": item.id,
        "item_type": item.item_type,
        "english_text": item.english_text,
        "chinese_meaning": item.chinese_meaning,
        "phonetic": item.phonetic,
        "part_of_speech": item.part_of_speech,
        "example_sentence": item.example_sentence,
        "plural_form": item.plural_form,
        "past_form": item.past_form,
        "semester": item.semester,
        "unit_name": item.unit_name,
        "source_note": getattr(item, "source_note", None),
        "rights_basis": getattr(item, "rights_basis", None),
    }


@router.post("/generate")
def generate_english_practice(request: EnglishGenerateRequest, db: Session = Depends(get_db)):
    grade = db.query(Grade).filter_by(grade_number=request.grade).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置，请先初始化年级字典")

    query = db.query(EnglishItem).filter_by(
        status="published", grade_id=grade.id, item_type=request.item_type
    )
    if request.semester:
        query = query.filter_by(semester=request.semester)
    if request.unit_name:
        query = query.filter_by(unit_name=request.unit_name)
    available = query.order_by(EnglishItem.id).all()
    # 单词/短语/句子练习按单元固定范围全部返回，打印时再按“多少遍”重复书写。
    selected = available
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
    render_kwargs: dict = {
        "grade": grade.display_name,
        "include_answer_sheet": request.include_answer_sheet,
    }
    if request.template_mode:
        render_kwargs["template_mode"] = request.template_mode
    if request.repetitions > 1:
        render_kwargs["repetitions"] = request.repetitions
    pdf_bytes = render_english_pdf(items, **render_kwargs)
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)
    user = resolve_user(db, http_request, request.model_dump())
    db.add(
        PrintJob(
            user_id=user.id if user else None,
            content_type="english_practice",
            template_code=request.template_mode or "english_standard",
            settings_json={
                "subject": "english",
                "grade": request.grade,
                "item_ids": request.item_ids,
                "include_answer_sheet": request.include_answer_sheet,
                "template_mode": request.template_mode,
                "repetitions": request.repetitions,
            },
            record_snapshot={"items": items},
            pdf_storage_key=print_id,
            status="completed",
        )
    )
    db.commit()
    return {
        "id": print_id,
        "status": "completed",
        "download_url": f"/api/v1/prints/{print_id}",
        "expires_minutes": settings.pdf_expire_minutes,
    }
