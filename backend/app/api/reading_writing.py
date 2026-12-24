from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.curriculum.outline import is_english_writing
from app.db import get_db
from app.models.models import Grade, PrintJob, ReadingPassage, ReadingQuestion, WritingTask
from app.services.reading_writing_pdf_service import (
    render_reading_batch_pdf,
    render_reading_pdf,
    render_writing_batch_pdf,
    render_writing_pdf,
)
from app.services.pdf_service import save_temporary_pdf
from app.services.user_tracking import resolve_user

router = APIRouter(prefix="/api/v1/mini", tags=["mini-reading-writing"])


def _reading_payload(item: ReadingPassage) -> dict:
    return {
        "id": item.id,
        "passage_code": item.passage_code,
        "title": item.title,
        "genre": item.genre,
        "difficulty": item.difficulty,
        "subject_code": item.subject_code,
        "semester": item.semester,
        "unit_name": item.unit_name,
        "source_note": getattr(item, "source_note", None),
        "rights_basis": getattr(item, "rights_basis", None),
    }


def _writing_payload(item: WritingTask) -> dict:
    subject_code = "english" if is_english_writing(item.subject_code, item.genre) else "chinese"
    return {
        "id": item.id,
        "subject": subject_code,
        "subject_code": subject_code,
        "content_type": "writing",
        "genre": item.genre,
        "title_or_prompt": item.title_or_prompt,
        "requirements": item.requirements,
        "suggested_length": item.suggested_length,
        "writing_lines": item.writing_lines,
        "outline_tips": item.outline_tips,
        "picture_prompt": item.picture_prompt,
        "semester": getattr(item, "semester", None),
        "unit_name": getattr(item, "unit_name", None),
        "source_note": getattr(item, "source_note", None),
        "rights_basis": getattr(item, "rights_basis", None),
    }


@router.get("/reading/passages")
def list_reading_passages(
    grade: int,
    subject: str | None = Query(default=None, pattern="^(chinese|english)$"),
    semester: str | None = Query(default=None, pattern="^(上册|下册)$"),
    unit_name: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    grade_row = db.query(Grade).filter_by(grade_number=grade).first()
    if grade_row is None:
        return {"items": [], "total": 0}
    query = db.query(ReadingPassage).filter_by(status="published", grade_id=grade_row.id)
    if subject:
        query = query.filter_by(subject_code=subject)
    if semester:
        query = query.filter_by(semester=semester)
    # Reading is scoped by grade/semester only (unit selection does not limit passages).
    items = query.order_by(ReadingPassage.id).all()[:limit]
    return {
        "items": [_reading_payload(item) for item in items],
        "total": len(items),
    }


@router.get("/writing/tasks")
def list_writing_tasks(
    grade: int,
    subject: str = Query(default="chinese", pattern="^(chinese|english)$"),
    semester: str | None = Query(default=None, pattern="^(上册|下册)$"),
    unit_name: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    grade_row = db.query(Grade).filter_by(grade_number=grade).first()
    if grade_row is None:
        return {"items": [], "total": 0}
    tasks = db.query(WritingTask).filter_by(status="published", grade_id=grade_row.id).order_by(WritingTask.id).all()
    want_english = subject == "english"
    tasks = [
        task
        for task in tasks
        if is_english_writing(getattr(task, "subject_code", None), getattr(task, "genre", None)) == want_english
    ]
    if semester:
        tasks = [task for task in tasks if getattr(task, "semester", None) == semester]
    # Writing is scoped by grade/semester only (unit selection does not limit tasks).
    tasks = tasks[:limit]
    return {
        "items": [_writing_payload(item) for item in tasks],
        "total": len(tasks),
    }


def _parse_direct_count(payload: dict, *, default: int = 10, maximum: int = 20) -> int:
    raw = payload.get("count", default)
    try:
        count = int(raw)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="题目数量格式不正确")
    if count < 1 or count > maximum:
        raise HTTPException(status_code=422, detail=f"题目数量需在 1 至 {maximum} 之间")
    return count


def _normalize_subject(payload: dict, default: str = "chinese") -> str:
    subject = str(payload.get("subject") or payload.get("subject_code") or default).strip().lower()
    if subject not in ("chinese", "english"):
        raise HTTPException(status_code=422, detail="学科仅支持 chinese 或 english")
    return subject


def _normalize_semester(payload: dict) -> str | None:
    semester = payload.get("semester")
    if semester in (None, ""):
        return None
    if semester not in ("上册", "下册"):
        raise HTTPException(status_code=422, detail="册次仅支持上册或下册")
    return semester


def _passage_questions(db: Session, passage: ReadingPassage) -> list[dict]:
    questions = db.query(ReadingQuestion).filter_by(passage_id=passage.id).order_by(ReadingQuestion.question_no).all()
    return [
        {
            "question_no": item.question_no,
            "question_type": item.question_type,
            "question_text": item.question_text,
            "options_json": item.options_json,
            "answer": item.answer,
            "explanation": item.explanation,
            "points": item.points,
        }
        for item in questions
    ]


def _reading_entry(db: Session, passage: ReadingPassage) -> dict:
    return {
        "passage": {
            "title": passage.title,
            "body": passage.body,
            "genre": passage.genre,
            "semester": passage.semester,
            "unit_name": passage.unit_name,
            "subject_code": passage.subject_code or "chinese",
            "source_note": getattr(passage, "source_note", None),
            "rights_basis": getattr(passage, "rights_basis", None),
        },
        "questions": _passage_questions(db, passage),
    }


def _writing_task_data(task: WritingTask) -> dict:
    subject_code = "english" if is_english_writing(task.subject_code, task.genre) else "chinese"
    return {
        "title_or_prompt": task.title_or_prompt,
        "genre": task.genre,
        "requirements": task.requirements,
        "suggested_length": task.suggested_length,
        "writing_lines": task.writing_lines,
        "picture_prompt": task.picture_prompt,
        "outline_tips": task.outline_tips,
        "subject_code": subject_code,
        "semester": task.semester,
        "unit_name": task.unit_name,
        "source_note": getattr(task, "source_note", None),
        "rights_basis": getattr(task, "rights_basis", None),
    }


@router.post("/reading/prints")
def create_reading_print(payload: dict, http_request: Request, db: Session = Depends(get_db)):
    grade_number = payload.get("grade")
    passage_id = payload.get("passage_id")
    include_answer_sheet = bool(payload.get("include_answer_sheet", True))
    template_mode = payload.get("template_mode")
    grade = db.query(Grade).filter_by(grade_number=grade_number).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置")

    entries: list[dict] = []
    settings: dict = {"include_answer_sheet": include_answer_sheet}
    if passage_id is not None:
        # Legacy single-passage print.
        passage = db.query(ReadingPassage).filter_by(id=passage_id, status="published", grade_id=grade.id).first()
        if passage is None:
            raise HTTPException(status_code=404, detail="阅读文章不存在或未发布")
        entries = [_reading_entry(db, passage)]
        subject_code = entries[0]["passage"]["subject_code"]
        settings.update({"passage_id": passage.id, "passage_ids": [passage.id], "subject_code": subject_code})
    else:
        subject_code = _normalize_subject(payload)
        semester = _normalize_semester(payload)
        count = _parse_direct_count(payload)
        query = db.query(ReadingPassage).filter_by(
            status="published", grade_id=grade.id, subject_code=subject_code
        )
        if semester:
            query = query.filter_by(semester=semester)
        passages = query.order_by(ReadingPassage.id).all()
        if not passages:
            raise HTTPException(status_code=404, detail="当前条件下暂无已发布阅读文章")
        selected = passages[:count]
        entries = [_reading_entry(db, passage) for passage in selected]
        settings.update({
            "subject_code": subject_code,
            "semester": semester,
            "count": count,
            "passage_ids": [passage.id for passage in selected],
        })

    pdf_bytes = render_reading_batch_pdf(
        entries,
        grade.display_name,
        include_answer_sheet=include_answer_sheet,
        template_mode=template_mode,
        subject_code=subject_code,
    )
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)
    user = resolve_user(db, http_request, payload)
    settings["subject"] = subject_code
    db.add(PrintJob(
        user_id=user.id if user else None,
        content_type="reading",
        template_code="reading_v11",
        settings_json=settings,
        record_snapshot={"items": entries},
        pdf_storage_key=print_id,
        status="completed",
    ))
    db.commit()
    return {
        "id": print_id,
        "status": "completed",
        "download_url": f"/api/v1/prints/{print_id}",
        "passage_ids": settings.get("passage_ids", []),
        "count": len(entries),
    }


@router.post("/writing/prints")
def create_writing_print(payload: dict, http_request: Request, db: Session = Depends(get_db)):
    grade_number = payload.get("grade")
    task_id = payload.get("task_id")
    grade = db.query(Grade).filter_by(grade_number=grade_number).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置")

    tasks_data: list[dict] = []
    settings: dict = {}
    subject_code = "chinese"
    if task_id is not None:
        # Legacy single-task print.
        task = db.query(WritingTask).filter_by(id=task_id, status="published", grade_id=grade.id).first()
        if task is None:
            raise HTTPException(status_code=404, detail="作文任务不存在或未发布")
        task_data = _writing_task_data(task)
        tasks_data = [task_data]
        subject_code = task_data["subject_code"]
        settings.update({"task_id": task.id, "task_ids": [task.id], "subject_code": subject_code})
    else:
        subject_code = _normalize_subject(payload)
        semester = _normalize_semester(payload)
        count = _parse_direct_count(payload)
        want_english = subject_code == "english"
        tasks = db.query(WritingTask).filter_by(status="published", grade_id=grade.id).order_by(WritingTask.id).all()
        matched = [
            task for task in tasks
            if is_english_writing(getattr(task, "subject_code", None), getattr(task, "genre", None)) == want_english
            and (not semester or getattr(task, "semester", None) == semester)
        ]
        if not matched:
            raise HTTPException(status_code=404, detail="当前条件下暂无已发布写作任务")
        selected = matched[:count]
        tasks_data = [_writing_task_data(task) for task in selected]
        settings.update({
            "subject_code": subject_code,
            "semester": semester,
            "count": count,
            "task_ids": [task.id for task in selected],
        })

    if len(tasks_data) == 1 and task_id is not None:
        pdf_bytes = render_writing_pdf(tasks_data[0], grade.display_name)
    else:
        pdf_bytes = render_writing_batch_pdf(tasks_data, grade.display_name, subject_code=subject_code)
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)
    user = resolve_user(db, http_request, payload)
    settings["subject"] = subject_code
    db.add(PrintJob(
        user_id=user.id if user else None,
        content_type="writing",
        template_code="writing_v11",
        settings_json=settings,
        record_snapshot={"items": tasks_data},
        pdf_storage_key=print_id,
        status="completed",
    ))
    db.commit()
    return {
        "id": print_id,
        "status": "completed",
        "download_url": f"/api/v1/prints/{print_id}",
        "task_ids": settings.get("task_ids", []),
        "count": len(tasks_data),
    }
