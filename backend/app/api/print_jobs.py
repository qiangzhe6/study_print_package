import random

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.models import Grade, MathWordProblem, PrintJob
from app.services.math_word_pdf_service import render_math_word_pdf
from app.services.pdf_service import save_temporary_pdf

router = APIRouter(prefix="/api/v1/mini", tags=["mini-print"])


@router.post("/print-jobs")
def create_mini_print_job(
    payload: dict,
    http_request: Request,
    db: Session = Depends(get_db),
):
    grade_number = payload.get("grade")
    item_ids = payload.get("item_ids") or []
    template_code = payload.get("template_code") or "math_word_standard"
    template_mode = payload.get("template_mode") or "standard"
    include_answer_sheet = bool(payload.get("include_answer_sheet", True))
    if not isinstance(grade_number, int) or grade_number < 1 or grade_number > 6:
        raise HTTPException(status_code=422, detail="年级必须为 1 至 6")
    if not isinstance(item_ids, list) or not item_ids or len(item_ids) > 50:
        raise HTTPException(status_code=422, detail="请选择 1 至 50 条资料")
    if len(set(item_ids)) != len(item_ids):
        raise HTTPException(status_code=422, detail="资料不能重复")

    grade = db.query(Grade).filter_by(grade_number=grade_number).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置")

    published = db.query(MathWordProblem).filter_by(status="published", grade_id=grade.id).all()
    by_id = {item.id: item for item in published}
    if any(item_id not in by_id for item_id in item_ids):
        raise HTTPException(status_code=404, detail="部分资料不存在或已下架")

    items = []
    for item_id in item_ids:
        item = by_id[item_id]
        items.append({
            "id": item.id,
            "stem": item.stem,
            "answer": item.answer,
            "explanation": item.explanation,
            "options_json": item.options_json,
            "difficulty": item.difficulty,
        })

    pdf_bytes = render_math_word_pdf(items, grade.display_name, template_mode, include_answer_sheet)
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)

    job = PrintJob(
        content_type="math_word_problem",
        template_code=template_code,
        settings_json={
            "template_mode": template_mode,
            "include_answer_sheet": include_answer_sheet,
            "item_ids": item_ids,
        },
        record_snapshot={"items": items},
        pdf_storage_key=print_id,
        status="completed",
    )
    db.add(job)
    db.commit()
    return {
        "id": print_id,
        "status": "completed",
        "download_url": f"/api/v1/prints/{print_id}",
    }


@router.post("/math/word-problems/generate")
def generate_word_problems(payload: dict, db: Session = Depends(get_db)):
    grade_number = payload.get("grade")
    count = payload.get("count", 10)
    difficulty = payload.get("difficulty")
    if not isinstance(grade_number, int) or grade_number < 1 or grade_number > 6:
        raise HTTPException(status_code=422, detail="年级必须为 1 至 6")
    if not isinstance(count, int) or count < 1 or count > 50:
        raise HTTPException(status_code=422, detail="题量必须为 1 至 50")

    grade = db.query(Grade).filter_by(grade_number=grade_number).first()
    if grade is None:
        return {"items": [], "total_available": 0}

    query = db.query(MathWordProblem).filter_by(status="published", grade_id=grade.id)
    if difficulty:
        query = query.filter_by(difficulty=difficulty)
    available = query.order_by(MathWordProblem.sort_order, MathWordProblem.id).all()
    selected = random.sample(available, min(count, len(available)))
    return {
        "items": [
            {
                "id": item.id,
                "stem": item.stem,
                "answer": item.answer,
                "explanation": item.explanation,
                "difficulty": item.difficulty,
                "options_json": item.options_json,
                "knowledge_tags": item.knowledge_tags,
            }
            for item in selected
        ],
        "total_available": len(available),
    }
