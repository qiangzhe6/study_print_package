import random

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.models import EnglishExercise, Grade, PrintJob
from app.services.english_v11_pdf_service import render_english_exercise_pdf
from app.services.pdf_service import save_temporary_pdf
from app.services.user_tracking import resolve_user

router = APIRouter(prefix="/api/v1/mini", tags=["mini-english"])


def _selection_seed(grade: int, semester: str | None, unit_name: str | None, exercise_type: str | None, count: int) -> str:
    return f"{grade}|{semester or ''}|{unit_name or ''}|{exercise_type or ''}|{count}"


def _select_direct_exercises(
    pool: list[EnglishExercise],
    count: int,
    *,
    grade: int,
    semester: str | None,
    unit_name: str | None,
    exercise_type: str | None,
) -> list[EnglishExercise]:
    """按题型规则抽取语法练习题，保证题型多样且不重复。

    * 数量等于题型数：每种题型各 1 题；
    * 数量少于题型数：随机抽取不重复的题型，每题型 1 题；
    * 数量多于题型数：先保证每种题型至少 1 题，剩余名额随机补足，不重复题目。
    """
    by_type: dict[str, list[EnglishExercise]] = {}
    for item in pool:
        by_type.setdefault(item.exercise_type or "grammar", []).append(item)
    types = sorted(by_type)
    if not types or count <= 0:
        return []
    rng = random.Random(_selection_seed(grade, semester, unit_name, exercise_type, count))
    for items in by_type.values():
        items.sort(key=lambda row: row.id)
    if count <= len(types):
        chosen_types = rng.sample(types, count)
        chosen_types.sort(key=types.index)
        return [rng.choice(by_type[t]) for t in chosen_types]
    selected: list[EnglishExercise] = []
    used: set[int] = set()
    for t in types:
        item = rng.choice(by_type[t])
        selected.append(item)
        used.add(item.id)
    rest = [item for t in types for item in by_type[t] if item.id not in used]
    remaining = min(count - len(types), len(rest))
    if remaining > 0:
        selected.extend(rng.sample(rest, remaining))
    return selected


def _exercise_payload(item: EnglishExercise) -> dict:
    return {
        "id": item.id,
        "subject": "english",
        "exercise_type": item.exercise_type,
        "prompt": item.prompt,
        "answer": item.answer,
        "explanation": item.explanation,
        "difficulty": item.difficulty,
        "semester": getattr(item, "semester", None),
        "unit_name": getattr(item, "unit_name", None),
        "source_note": getattr(item, "source_note", None),
        "rights_basis": getattr(item, "rights_basis", None),
    }


@router.get("/english/exercises")
def list_english_exercises(
    grade: int,
    exercise_type: str | None = None,
    semester: str | None = Query(default=None, pattern="^(上册|下册)$"),
    unit_name: str | None = None,
    db: Session = Depends(get_db),
):
    grade_row = db.query(Grade).filter_by(grade_number=grade).first()
    if grade_row is None:
        return {"items": [], "total": 0}
    query = db.query(EnglishExercise).filter_by(status="published", grade_id=grade_row.id)
    if exercise_type:
        query = query.filter_by(exercise_type=exercise_type)
    if semester:
        query = query.filter_by(semester=semester)
    if unit_name:
        query = query.filter_by(unit_name=unit_name)
    items = query.all()
    return {
        "items": [_exercise_payload(item) for item in items],
        "total": len(items),
    }


def _exercise_data(item: EnglishExercise) -> dict:
    return {
        "id": item.id,
        "prompt": item.prompt,
        "answer": item.answer,
        "explanation": item.explanation,
        "exercise_type": item.exercise_type,
        "difficulty": item.difficulty,
        "semester": getattr(item, "semester", None),
        "unit_name": getattr(item, "unit_name", None),
        "source_note": getattr(item, "source_note", None),
        "rights_basis": getattr(item, "rights_basis", None),
    }


def _direct_exercise_payload(payload: dict, db: Session) -> tuple[Grade, list[dict], dict]:
    grade_number = payload.get("grade")
    grade = db.query(Grade).filter_by(grade_number=grade_number).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置")
    try:
        count = int(payload.get("count", 4))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="题目数量格式不正确")
    if count < 1 or count > 50:
        raise HTTPException(status_code=422, detail="题目数量需在 1 至 50 之间")
    semester = payload.get("semester")
    if semester in ("", None):
        semester = None
    elif semester not in ("上册", "下册"):
        raise HTTPException(status_code=422, detail="册次仅支持上册或下册")
    unit_name = str(payload.get("unit_name") or "").strip() or None
    exercise_type = str(payload.get("exercise_type") or "").strip() or None
    query = db.query(EnglishExercise).filter_by(status="published", grade_id=grade.id)
    if semester:
        query = query.filter_by(semester=semester)
    if unit_name:
        query = query.filter_by(unit_name=unit_name)
    if exercise_type:
        query = query.filter_by(exercise_type=exercise_type)
    pool = query.order_by(EnglishExercise.id).all()
    if not pool:
        raise HTTPException(status_code=404, detail="当前条件下暂无已发布语法练习")
    selected = _select_direct_exercises(
        pool,
        count,
        grade=grade_number,
        semester=semester,
        unit_name=unit_name,
        exercise_type=exercise_type,
    )
    items = [_exercise_data(item) for item in selected]
    settings = {
        "semester": semester,
        "unit_name": unit_name,
        "exercise_type": exercise_type,
        "requested_count": count,
        "item_ids": [item.id for item in selected],
        "exercise_types": sorted({item.exercise_type for item in selected}),
    }
    return grade, items, settings


@router.post("/english/exercise-selection")
def select_english_exercises(payload: dict, db: Session = Depends(get_db)):
    """预览用：按与打印相同的规则返回本次将选中的语法练习。"""
    _grade, items, settings = _direct_exercise_payload(payload, db)
    return {
        "count": len(items),
        "requested_count": settings["requested_count"],
        "exercise_types": settings["exercise_types"],
        "items": items,
    }


@router.post("/english/prints")
def create_english_exercise_print(payload: dict, http_request: Request, db: Session = Depends(get_db)):
    include_answer_sheet = bool(payload.get("include_answer_sheet", True))
    item_ids = payload.get("item_ids")
    if item_ids is not None:
        # Legacy path: explicit item ids (still used by existing callers/tests).
        if not isinstance(item_ids, list) or not item_ids or len(item_ids) > 50:
            raise HTTPException(status_code=422, detail="请选择 1 至 50 条英语练习")
        if len(set(item_ids)) != len(item_ids):
            raise HTTPException(status_code=422, detail="英语练习不能重复")
        grade = db.query(Grade).filter_by(grade_number=payload.get("grade")).first()
        if grade is None:
            raise HTTPException(status_code=404, detail="年级资料尚未配置")
        available = db.query(EnglishExercise).filter_by(status="published", grade_id=grade.id).all()
        by_id = {item.id: item for item in available}
        if any(item_id not in by_id for item_id in item_ids):
            raise HTTPException(status_code=404, detail="部分英语练习不存在或未发布")
        items = [_exercise_data(by_id[item_id]) for item_id in item_ids]
        settings = {"include_answer_sheet": include_answer_sheet, "item_ids": list(item_ids)}
    else:
        grade, items, settings = _direct_exercise_payload(payload, db)
        settings["include_answer_sheet"] = include_answer_sheet
    pdf_bytes = render_english_exercise_pdf(items, grade.display_name, include_answer_sheet)
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)
    user = resolve_user(db, http_request, payload)
    settings["subject"] = "english"
    db.add(PrintJob(
        user_id=user.id if user else None,
        content_type="english_exercise",
        template_code="english_exercise_v11",
        settings_json=settings,
        record_snapshot={"items": items},
        pdf_storage_key=print_id,
        status="completed",
    ))
    db.commit()
    return {
        "id": print_id,
        "status": "completed",
        "download_url": f"/api/v1/prints/{print_id}",
        "count": len(items),
        "item_ids": settings.get("item_ids", []),
        "exercise_types": settings.get("exercise_types", []),
    }
