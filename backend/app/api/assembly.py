from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.chinese import _item_payload as _chinese_item_payload
from app.api.english import _item_payload as _english_item_payload
from app.api.english_exercises import _exercise_data
from app.api.print_jobs import _word_problem_payload
from app.api.reading_writing import _reading_entry, _writing_task_data
from app.db import get_db
from app.models.models import (
    ChineseItem,
    EnglishExercise,
    EnglishItem,
    Grade,
    MathWordProblem,
    PrintJob,
    ReadingPassage,
    WritingTask,
)
from app.services.assembly_pdf_service import render_assembly_pdf
from app.services.pdf_service import save_temporary_pdf
from app.services.user_tracking import resolve_user

router = APIRouter(prefix="/api/v1/mini", tags=["mini-assembly"])

SUBJECT_LABELS = {"math": "数学", "chinese": "语文", "english": "英语"}
SUBJECT_TYPES = {
    "math": {"oral", "word"},
    "chinese": {"character", "word", "dictation", "poem", "article", "reading", "writing"},
    "english": {"word", "phrase", "sentence", "exercise", "reading", "writing"},
}
SECTION_TITLES = {
    "math": {"oral": "口算", "word": "应用题"},
    "chinese": {
        "character": "生字",
        "word": "词语",
        "dictation": "听写",
        "poem": "古诗文",
        "article": "课文",
        "reading": "阅读理解",
        "writing": "作文",
    },
    "english": {
        "word": "单词",
        "phrase": "短语",
        "sentence": "句子",
        "exercise": "语法句型",
        "reading": "阅读理解",
        "writing": "作文",
    },
}


def _default_section_title(subject: str, section_type: str) -> str:
    return SECTION_TITLES.get(subject, {}).get(section_type, section_type)


def _as_int(value) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def _validate_ids(raw, label: str) -> list[int]:
    if not isinstance(raw, list) or not raw:
        raise HTTPException(status_code=422, detail=f"{label}需要选择 1 至 50 条资料")
    if len(raw) > 50:
        raise HTTPException(status_code=422, detail=f"{label}最多选择 50 条资料")
    ids: list[int] = []
    for value in raw:
        item_id = _as_int(value)
        if item_id is None or item_id <= 0:
            raise HTTPException(status_code=422, detail=f"{label}资料编号不正确")
        ids.append(item_id)
    if len(set(ids)) != len(ids):
        raise HTTPException(status_code=422, detail=f"{label}资料不能重复")
    return ids


def _validate_oral_items(raw) -> list[dict]:
    if not isinstance(raw, list) or not raw:
        raise HTTPException(status_code=422, detail="口算需要 1 至 50 道题目")
    if len(raw) > 50:
        raise HTTPException(status_code=422, detail="口算最多 50 道题目")
    items: list[dict] = []
    for index, source in enumerate(raw, start=1):
        if not isinstance(source, dict):
            raise HTTPException(status_code=422, detail="口算题目数据格式不正确")
        operation = str(source.get("operation") or "")
        left = _as_int(source.get("left"))
        right = _as_int(source.get("right"))
        answer = _as_int(source.get("answer"))
        remainder = _as_int(source.get("remainder", 0))
        if operation not in {"add", "subtract", "multiply", "divide"}:
            raise HTTPException(status_code=422, detail="口算运算类型不正确")
        if left is None or right is None or answer is None or remainder is None:
            raise HTTPException(status_code=422, detail="口算题目数据格式不正确")
        if left < 0 or right <= 0 or remainder < 0:
            raise HTTPException(status_code=422, detail="口算题目数值超出范围")
        valid = False
        if operation == "add":
            valid = remainder == 0 and answer == left + right
        elif operation == "subtract":
            valid = remainder == 0 and left >= right and answer == left - right
        elif operation == "multiply":
            valid = remainder == 0 and answer == left * right
        else:
            quotient, expected_remainder = divmod(left, right)
            valid = answer == quotient and remainder == expected_remainder
        if not valid:
            raise HTTPException(status_code=422, detail="口算题目答案校验失败，请重新生成")
        items.append(
            {
                "number": index,
                "operation": operation,
                "left": left,
                "right": right,
                "answer": answer,
                "remainder": remainder,
            }
        )
    return items


def _load_db_items(
    db: Session,
    subject: str,
    section_type: str,
    ids: list[int],
    grade: Grade,
) -> list[dict]:
    if section_type == "reading":
        rows = (
            db.query(ReadingPassage)
            .filter_by(status="published", grade_id=grade.id)
            .all()
        )
        by_id = {row.id: row for row in rows}
        if any(item_id not in by_id for item_id in ids):
            raise HTTPException(status_code=404, detail="部分阅读文章不存在或已下架，请重新组卷")
        selected = [by_id[item_id] for item_id in ids]
        if any(
            str(getattr(row, "subject_code", None) or "chinese").lower() != subject
            for row in selected
        ):
            raise HTTPException(status_code=422, detail="所选阅读文章与学科不匹配")
        return [_reading_entry(db, row) for row in selected]

    if section_type == "writing":
        rows = (
            db.query(WritingTask)
            .filter_by(status="published", grade_id=grade.id)
            .all()
        )
        by_id = {row.id: row for row in rows}
        if any(item_id not in by_id for item_id in ids):
            raise HTTPException(status_code=404, detail="部分作文任务不存在或已下架，请重新组卷")
        tasks = [_writing_task_data(by_id[item_id]) for item_id in ids]
        if any(task.get("subject_code") != subject for task in tasks):
            raise HTTPException(status_code=422, detail="所选作文任务与学科不匹配")
        return tasks

    if subject == "math":
        rows = (
            db.query(MathWordProblem)
            .filter_by(status="published", grade_id=grade.id)
            .all()
        )
        by_id = {row.id: row for row in rows}
        if any(item_id not in by_id for item_id in ids):
            raise HTTPException(status_code=404, detail="部分资料不存在或已下架，请重新组卷")
        return [_word_problem_payload(by_id[item_id]) for item_id in ids]

    if subject == "chinese":
        rows = (
            db.query(ChineseItem)
            .filter_by(status="published", grade_id=grade.id)
            .all()
        )
        by_id = {row.id: row for row in rows}
        if any(item_id not in by_id for item_id in ids):
            raise HTTPException(status_code=404, detail="部分资料不存在或已下架，请重新组卷")
        items = [_chinese_item_payload(by_id[item_id]) for item_id in ids]
        if any(str(item.get("item_type") or "") != section_type for item in items):
            raise HTTPException(status_code=422, detail="所选语文资料与题型不匹配")
        return items

    if section_type == "exercise":
        rows = (
            db.query(EnglishExercise)
            .filter_by(status="published", grade_id=grade.id)
            .all()
        )
        by_id = {row.id: row for row in rows}
        if any(item_id not in by_id for item_id in ids):
            raise HTTPException(status_code=404, detail="部分资料不存在或已下架，请重新组卷")
        return [_exercise_data(by_id[item_id]) for item_id in ids]

    rows = (
        db.query(EnglishItem)
        .filter_by(status="published", grade_id=grade.id)
        .all()
    )
    by_id = {row.id: row for row in rows}
    if any(item_id not in by_id for item_id in ids):
        raise HTTPException(status_code=404, detail="部分资料不存在或已下架，请重新组卷")
    items = [_english_item_payload(by_id[item_id]) for item_id in ids]
    if any(str(item.get("item_type") or "") != section_type for item in items):
        raise HTTPException(status_code=422, detail="所选英语资料与题型不匹配")
    return items


@router.post("/assembly/prints")
def create_assembly_print(
    payload: dict,
    http_request: Request,
    db: Session = Depends(get_db),
):
    """Compose the selected question types and counts into one A4 exam paper."""
    grade_number = _as_int(payload.get("grade"))
    if grade_number is None or grade_number < 1 or grade_number > 6:
        raise HTTPException(status_code=422, detail="年级必须为 1 至 6")
    subject = str(payload.get("subject") or "").strip().lower()
    if subject not in SUBJECT_TYPES:
        raise HTTPException(status_code=422, detail="学科仅支持数学、语文或英语")

    raw_sections = payload.get("sections")
    if not isinstance(raw_sections, list) or not raw_sections:
        raise HTTPException(status_code=422, detail="请至少选择题型并设置数量")
    if len(raw_sections) > 10:
        raise HTTPException(status_code=422, detail="题型数量过多，请减少组卷题型")

    grade = db.query(Grade).filter_by(grade_number=grade_number).first()
    if grade is None:
        raise HTTPException(status_code=404, detail="年级资料尚未配置，请先初始化年级字典")

    include_answer_sheet = bool(payload.get("include_answer_sheet", True))
    resolved_sections: list[dict] = []
    settings_sections: list[dict] = []
    seen_types: set[str] = set()
    total_items = 0

    for raw_section in raw_sections:
        if not isinstance(raw_section, dict):
            raise HTTPException(status_code=422, detail="题型设置格式不正确")
        section_type = str(raw_section.get("type") or "").strip()
        if section_type not in SUBJECT_TYPES[subject]:
            raise HTTPException(status_code=422, detail="题型与所选学科不匹配")
        if section_type in seen_types:
            raise HTTPException(status_code=422, detail="同一题型不能重复组卷")
        seen_types.add(section_type)

        title = str(raw_section.get("title") or "").strip() or _default_section_title(subject, section_type)
        if subject == "math" and section_type == "oral":
            items = _validate_oral_items(raw_section.get("items"))
            settings_sections.append(
                {"type": section_type, "title": title, "count": len(items)}
            )
        else:
            ids = _validate_ids(raw_section.get("item_ids"), title)
            items = _load_db_items(db, subject, section_type, ids, grade)
            settings_sections.append(
                {
                    "type": section_type,
                    "title": title,
                    "count": len(items),
                    "item_ids": ids,
                }
            )
        total_items += len(items)
        if total_items > 300:
            raise HTTPException(status_code=422, detail="组卷题目总数不能超过 300 题")
        resolved_sections.append({"type": section_type, "title": title, "items": items})

    if not resolved_sections:
        raise HTTPException(status_code=422, detail="请至少选择一种有资料的题型")

    grade_label = str(payload.get("grade_label") or grade.display_name).strip() or grade.display_name
    default_title = f"{grade_label}{SUBJECT_LABELS[subject]}智能组卷"
    title = str(payload.get("title") or default_title).strip() or default_title

    pdf_bytes = render_assembly_pdf(
        grade_label=grade_label,
        title=title,
        subject=subject,
        sections=resolved_sections,
        include_answer_sheet=include_answer_sheet,
    )
    print_id, path = save_temporary_pdf(pdf_bytes)
    http_request.app.state.print_jobs[print_id] = (path, pdf_bytes)

    user = resolve_user(db, http_request, payload)
    db.add(
        PrintJob(
            user_id=user.id if user else None,
            content_type=f"{subject}_assembly",
            template_code="assembly_v1",
            settings_json={
                "subject": subject,
                "grade": grade_number,
                "semester": payload.get("semester"),
                "unit_name": payload.get("unit_name"),
                "include_answer_sheet": include_answer_sheet,
                "sections": settings_sections,
            },
            record_snapshot={"sections": settings_sections},
            pdf_storage_key=print_id,
            status="completed",
        )
    )
    db.commit()

    return {
        "id": print_id,
        "status": "completed",
        "download_url": f"/api/v1/prints/{print_id}",
        "count": total_items,
        "sections": settings_sections,
    }
