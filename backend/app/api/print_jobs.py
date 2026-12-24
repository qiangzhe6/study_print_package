import random

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.models import Grade, MathWordProblem, PrintJob
from app.services.math_word_pdf_service import render_math_word_pdf
from app.services.pdf_service import save_temporary_pdf
from app.services.user_tracking import resolve_user

router = APIRouter(prefix="/api/v1/mini", tags=["mini-print"])


def _word_problem_payload(item: MathWordProblem) -> dict:
    return {
        "id": item.id,
        "stem": item.stem,
        "answer": item.answer,
        "explanation": item.explanation,
        "options_json": item.options_json,
        "difficulty": item.difficulty,
        "question_type": item.question_type,
        "knowledge_point": item.knowledge_point,
        "knowledge_tags": item.knowledge_tags,
        "semester": item.semester,
        "unit_name": item.unit_name,
        "content_type": "calculation" if item.question_type == "计算练习" else "word_problem",
        "source_note": getattr(item, "source_note", None),
        "rights_basis": getattr(item, "rights_basis", None),
    }


@router.post("/print-jobs")
def create_mini_print_job(
    payload: dict,
    http_request: Request,
    db: Session = Depends(get_db),
):
    grade_number = payload.get("grade")
    item_ids = payload.get("item_ids") or []
    template_code = payload.get("template_code") or "math_word_standard"
    template_mode = payload.get("template_mode") or "blank"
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

    items = [_word_problem_payload(by_id[item_id]) for item_id in item_ids]

    pdf_bytes = render_math_word_pdf(items, grade.display_name, template_mode, include_answer_sheet)
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)

    user = resolve_user(db, http_request, payload)
    job = PrintJob(
        user_id=user.id if user else None,
        content_type="math_word_problem",
        template_code=template_code,
        settings_json={
            "template_mode": template_mode,
            "include_answer_sheet": include_answer_sheet,
            "item_ids": item_ids,
            "subject": "math",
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
    question_type = payload.get("question_type")
    content_type = payload.get("content_type")
    semester = payload.get("semester")
    unit_name = payload.get("unit_name")
    if not question_type and content_type:
        if content_type == "calculation":
            question_type = "计算练习"
        elif content_type == "thinking":
            question_type = "思维综合题"
        elif content_type != "word_problem":
            question_type = content_type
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
    if question_type:
        query = query.filter_by(question_type=question_type)
    else:
        # 应用题模式默认只返回应用题，不混入纯计算练习。
        query = query.filter(MathWordProblem.question_type != "计算练习")
    if semester:
        query = query.filter_by(semester=semester)
    if unit_name:
        query = query.filter_by(unit_name=unit_name)
    available = query.order_by(MathWordProblem.sort_order, MathWordProblem.id).all()
    selected_type = question_type
    if not selected_type and available:
        # 同一份练习只出现一种题型：优先按当前难度对应的主类型抽取。
        counts: dict[str, int] = {}
        for item in available:
            key = item.question_type or "应用题"
            counts[key] = counts.get(key, 0) + 1
        preferred = "思维综合题" if difficulty == "advanced" else "应用题"
        if preferred in counts:
            selected_type = preferred
        else:
            selected_type = sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[0][0]
        available = [item for item in available if (item.question_type or "应用题") == selected_type]
    selected = random.sample(available, min(count, len(available)))
    return {
        "items": [_word_problem_payload(item) for item in selected],
        "total_available": len(available),
        "question_type": selected_type,
    }
