from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.models import EnglishExercise, Grade, PrintJob
from app.services.english_v11_pdf_service import render_english_exercise_pdf
from app.services.pdf_service import save_temporary_pdf

router = APIRouter(prefix="/api/v1/mini", tags=["mini-english"])


@router.get("/english/exercises")
def list_english_exercises(grade: int, exercise_type: str | None = None, db: Session = Depends(get_db)):
    grade_row = db.query(Grade).filter_by(grade_number=grade).first()
    if grade_row is None:
        return {"items": [], "total": 0}
    query = db.query(EnglishExercise).filter_by(status="published", grade_id=grade_row.id)
    if exercise_type:
        query = query.filter_by(exercise_type=exercise_type)
    items = query.all()
    return {
        "items": [{"id": item.id, "exercise_type": item.exercise_type, "prompt": item.prompt, "answer": item.answer, "explanation": item.explanation, "difficulty": item.difficulty} for item in items],
        "total": len(items),
    }


@router.post("/english/prints")
def create_english_exercise_print(payload: dict, http_request: Request, db: Session = Depends(get_db)):
    grade_number = payload.get("grade")
    item_ids = payload.get("item_ids") or []
    include_answer_sheet = bool(payload.get("include_answer_sheet", True))
    if not isinstance(item_ids, list) or not item_ids or len(item_ids) > 50:
        raise HTTPException(status_code=422, detail="请选择 1 至 50 条英语练习")
    if len(set(item_ids)) != len(item_ids):
        raise HTTPException(status_code=422, detail="英语练习不能重复")
    grade = db.query(Grade).filter_by(grade_number=grade_number).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置")
    available = db.query(EnglishExercise).filter_by(status="published", grade_id=grade.id).all()
    by_id = {item.id: item for item in available}
    if any(item_id not in by_id for item_id in item_ids):
        raise HTTPException(status_code=404, detail="部分英语练习不存在或未发布")
    items = [{"prompt": by_id[item_id].prompt, "answer": by_id[item_id].answer, "explanation": by_id[item_id].explanation} for item_id in item_ids]
    pdf_bytes = render_english_exercise_pdf(items, grade.display_name, include_answer_sheet)
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)
    db.add(PrintJob(content_type="english_exercise", template_code="english_exercise_v11", settings_json={"include_answer_sheet": include_answer_sheet, "item_ids": item_ids}, record_snapshot={"items": items}, pdf_storage_key=print_id, status="completed"))
    db.commit()
    return {"id": print_id, "status": "completed", "download_url": f"/api/v1/prints/{print_id}"}
