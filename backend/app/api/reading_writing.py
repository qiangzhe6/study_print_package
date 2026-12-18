from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.models import Grade, PrintJob, ReadingPassage, ReadingQuestion, WritingTask
from app.services.reading_writing_pdf_service import render_reading_pdf, render_writing_pdf
from app.services.pdf_service import save_temporary_pdf

router = APIRouter(prefix="/api/v1/mini", tags=["mini-reading-writing"])


@router.get("/reading/passages")
def list_reading_passages(grade: int, db: Session = Depends(get_db)):
    grade_row = db.query(Grade).filter_by(grade_number=grade).first()
    if grade_row is None:
        return {"items": [], "total": 0}
    items = db.query(ReadingPassage).filter_by(status="published", grade_id=grade_row.id).all()
    return {
        "items": [{"id": item.id, "passage_code": item.passage_code, "title": item.title, "genre": item.genre, "difficulty": item.difficulty} for item in items],
        "total": len(items),
    }


@router.post("/reading/prints")
def create_reading_print(payload: dict, http_request: Request, db: Session = Depends(get_db)):
    grade_number = payload.get("grade")
    passage_id = payload.get("passage_id")
    include_answer_sheet = bool(payload.get("include_answer_sheet", True))
    grade = db.query(Grade).filter_by(grade_number=grade_number).first()
    passage = db.query(ReadingPassage).filter_by(id=passage_id, status="published", grade_id=grade.id if grade else None).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置")
    if passage is None:
        raise HTTPException(status_code=404, detail="阅读文章不存在或未发布")
    questions = db.query(ReadingQuestion).filter_by(passage_id=passage.id).order_by(ReadingQuestion.question_no).all()
    passage_data = {"title": passage.title, "body": passage.body}
    question_data = [{"question_text": item.question_text, "answer": item.answer, "explanation": item.explanation} for item in questions]
    pdf_bytes = render_reading_pdf(passage_data, question_data, grade.display_name, include_answer_sheet)
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)
    db.add(PrintJob(content_type="reading", template_code="reading_v11", settings_json={"include_answer_sheet": include_answer_sheet, "passage_id": passage.id}, record_snapshot={"passage": passage_data, "questions": question_data}, pdf_storage_key=print_id, status="completed"))
    db.commit()
    return {"id": print_id, "status": "completed", "download_url": f"/api/v1/prints/{print_id}"}


@router.post("/writing/prints")
def create_writing_print(payload: dict, http_request: Request, db: Session = Depends(get_db)):
    grade_number = payload.get("grade")
    task_id = payload.get("task_id")
    grade = db.query(Grade).filter_by(grade_number=grade_number).first()
    task = db.query(WritingTask).filter_by(id=task_id, status="published", grade_id=grade.id if grade else None).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置")
    if task is None:
        raise HTTPException(status_code=404, detail="作文任务不存在或未发布")
    task_data = {
        "title_or_prompt": task.title_or_prompt,
        "requirements": task.requirements,
        "writing_lines": task.writing_lines,
    }
    pdf_bytes = render_writing_pdf(task_data, grade.display_name)
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)
    db.add(PrintJob(content_type="writing", template_code="writing_v11", settings_json={"task_id": task.id}, record_snapshot={"task": task_data}, pdf_storage_key=print_id, status="completed"))
    db.commit()
    return {"id": print_id, "status": "completed", "download_url": f"/api/v1/prints/{print_id}"}
