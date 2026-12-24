"""Admin operations APIs: data overview, content library and user list.

These endpoints back the redesigned admin web.  They are intentionally
separate from the legacy import workflow in :mod:`app.api.admin` so the
import APIs keep working unchanged.
"""

from __future__ import annotations

import json
import math
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.api.admin import require_permission
from app.curriculum.outline import (
    PROVENANCE_ORIGINAL,
    PROVENANCE_USER,
    PROVENANCE_WEB,
    is_english_writing,
)
from app.db import get_db
from app.models.models import (
    Admin,
    AdminAuditLog,
    ChineseItem,
    ContentAuditLog,
    EnglishExercise,
    EnglishItem,
    Grade,
    MathWordProblem,
    MiniUserVisit,
    PrintJob,
    ReadingPassage,
    ReadingQuestion,
    User,
    V12Content,
    WritingTask,
)

router = APIRouter(prefix="/api/v1/admin", tags=["admin-ops"])

APP_TZ = ZoneInfo("Asia/Shanghai")
SUBJECT_LABELS = {"math": "数学", "chinese": "语文", "english": "英语"}
CONTENT_TYPES = {
    "math": [
        {"code": "word_problem", "label": "应用题"},
        {"code": "thinking", "label": "思维综合题"},
        {"code": "calculation", "label": "计算练习"},
    ],
    "chinese": [
        {"code": "character", "label": "生字"},
        {"code": "word", "label": "词语"},
        {"code": "reading", "label": "阅读理解"},
        {"code": "writing", "label": "作文"},
        {"code": "poem", "label": "古诗"},
        {"code": "dictation", "label": "听写"},
        {"code": "article", "label": "课文"},
    ],
    "english": [
        {"code": "word", "label": "单词"},
        {"code": "exercise", "label": "语法练习"},
        {"code": "reading", "label": "阅读理解"},
        {"code": "writing", "label": "写作练习"},
        {"code": "phrase", "label": "短语"},
        {"code": "sentence", "label": "句子"},
    ],
}
MATH_TYPE_TO_QUESTION_TYPE = {
    "word_problem": "应用题",
    "thinking": "思维综合题",
    "calculation": "计算练习",
}
QUESTION_TYPE_TO_MATH_TYPE = {value: key for key, value in MATH_TYPE_TO_QUESTION_TYPE.items()}
VALID_STATUSES = ("draft", "review", "published", "disabled")
VALID_PROVENANCE = (PROVENANCE_USER, PROVENANCE_ORIGINAL, PROVENANCE_WEB)
TYPE_LABELS = {
    subject: {item["code"]: item["label"] for item in rows}
    for subject, rows in CONTENT_TYPES.items()
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _local_date(value: datetime | None) -> date | None:
    aware = _ensure_aware(value)
    return aware.astimezone(APP_TZ).date() if aware else None


def _local_day_start_utc(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=APP_TZ).astimezone(timezone.utc)


def _iso(value: datetime | None) -> str | None:
    aware = _ensure_aware(value)
    return aware.isoformat() if aware else None


def _snippet(value, limit: int = 80) -> str:
    text = "" if value is None else str(value).strip().replace("\r", " ")
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    return f"{text[:limit]}…"


def _optional_text(value, limit: int | None = None) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    return text[:limit] if limit else text


def _json_safe(value):
    try:
        json.dumps(value, ensure_ascii=False)
        return value
    except (TypeError, ValueError):
        return json.loads(json.dumps(value, ensure_ascii=False, default=str))


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------

def _job_subject(content_type: str | None, settings_json: dict | None) -> str | None:
    settings = settings_json if isinstance(settings_json, dict) else {}
    subject = str(settings.get("subject") or settings.get("subject_code") or "").strip().lower()
    if subject in SUBJECT_LABELS:
        return subject
    code = str(content_type or "").strip().lower()
    if code.startswith("math_") or code in {"math", "oral"}:
        return "math"
    if code.startswith("chinese_"):
        return "chinese"
    if code.startswith("english_"):
        return "english"
    if code.startswith("reading") or code.startswith("writing") or code == "assembly":
        return None
    return None


def _subject_usage(jobs: list[tuple[str | None, dict | None, str | None]]) -> list[dict]:
    counts = {code: 0 for code in SUBJECT_LABELS}
    for content_type, settings_json, status in jobs:
        if status == "failed":
            continue
        subject = _job_subject(content_type, settings_json)
        if subject in counts:
            counts[subject] += 1
    total = sum(counts.values())
    result = []
    for code in ("math", "chinese", "english"):
        count = counts[code]
        result.append(
            {
                "subject": code,
                "label": SUBJECT_LABELS[code],
                "count": count,
                "percent": round(count * 100 / total, 1) if total else 0.0,
            }
        )
    return result


def _build_trend_points(
    days: int,
    today: date,
    visit_times: list[datetime],
    print_times: list[datetime],
    registration_times: list[datetime],
) -> list[dict]:
    start = today - timedelta(days=days - 1)
    buckets: dict[date, dict[str, int]] = {
        start + timedelta(days=index): {"visits": 0, "prints": 0, "registrations": 0}
        for index in range(days)
    }
    for value in visit_times:
        day = _local_date(value)
        if day in buckets:
            buckets[day]["visits"] += 1
    for value in print_times:
        day = _local_date(value)
        if day in buckets:
            buckets[day]["prints"] += 1
    for value in registration_times:
        day = _local_date(value)
        if day in buckets:
            buckets[day]["registrations"] += 1
    points = []
    for day in sorted(buckets):
        item = buckets[day]
        points.append(
            {
                "date": day.isoformat(),
                "label": day.strftime("%m-%d"),
                "visits": item["visits"],
                "prints": item["prints"],
                "registrations": item["registrations"],
            }
        )
    return points


@router.get("/overview")
def admin_overview(
    days: int = Query(default=7, ge=7, le=90),
    admin: Admin = Depends(require_permission("dashboard.read")),
    db: Session = Depends(get_db),
):
    if days not in (7, 30, 90):
        raise HTTPException(status_code=422, detail="趋势周期仅支持 7、30 或 90 天")

    content_models = (
        MathWordProblem,
        ChineseItem,
        EnglishItem,
        EnglishExercise,
        ReadingPassage,
        WritingTask,
    )
    content_count = sum(db.query(model).count() for model in content_models)
    published_content_count = sum(
        db.query(model).filter_by(status="published").count() for model in content_models
    )
    user_count = db.query(User).filter(User.status != "deleted").count()
    counted_print_statuses = ("completed", "expired")
    print_count = db.query(PrintJob).filter(PrintJob.status.in_(counted_print_statuses)).count()

    now_local = datetime.now(APP_TZ)
    today = now_local.date()
    today_start_utc = _local_day_start_utc(today)
    today_visits = db.query(MiniUserVisit).filter(MiniUserVisit.visited_at >= today_start_utc).count()
    today_prints = (
        db.query(PrintJob)
        .filter(
            PrintJob.created_at >= today_start_utc,
            PrintJob.status.in_(counted_print_statuses),
        )
        .count()
    )

    range_start_day = today - timedelta(days=days - 1)
    range_start_utc = _local_day_start_utc(range_start_day)
    visit_rows = (
        db.query(MiniUserVisit.visited_at)
        .filter(MiniUserVisit.visited_at >= range_start_utc)
        .all()
    )
    print_rows = (
        db.query(PrintJob.created_at)
        .filter(
            PrintJob.created_at >= range_start_utc,
            PrintJob.status.in_(counted_print_statuses),
        )
        .all()
    )
    registration_rows = (
        db.query(User.created_at)
        .filter(User.created_at >= range_start_utc, User.status != "deleted")
        .all()
    )
    points = _build_trend_points(
        days,
        today,
        [row[0] for row in visit_rows],
        [row[0] for row in print_rows],
        [row[0] for row in registration_rows],
    )

    jobs = db.query(PrintJob.content_type, PrintJob.settings_json, PrintJob.status).all()
    subject_usage = _subject_usage([(row[0], row[1], row[2]) for row in jobs])

    return {
        "totals": {
            "content_count": content_count,
            "published_content_count": published_content_count,
            "user_count": user_count,
            "print_count": print_count,
            "today_visits": today_visits,
            "today_prints": today_prints,
        },
        "trends": {
            "days": days,
            "points": points,
        },
        "subject_usage": subject_usage,
        "generated_at": _iso(_utcnow()),
    }


# ---------------------------------------------------------------------------
# Content library
# ---------------------------------------------------------------------------

def _content_types_or_404(subject: str, content_type: str | None) -> str:
    if subject not in CONTENT_TYPES:
        raise HTTPException(status_code=422, detail="学科仅支持数学、语文或英语")
    labels = TYPE_LABELS[subject]
    code = content_type or CONTENT_TYPES[subject][0]["code"]
    if code not in labels:
        raise HTTPException(status_code=422, detail="资料题型与所选学科不匹配")
    return code


def _grade_rows(db: Session):
    rows = db.query(Grade.id, Grade.grade_number, Grade.display_name).order_by(Grade.grade_number).all()
    return [(row[0], int(row[1]), str(row[2])) for row in rows]


def _content_stats(db: Session) -> dict:
    grade_rows = _grade_rows(db)
    grade_map = {grade_id: grade_number for grade_id, grade_number, _label in grade_rows}
    subjects: dict[str, dict] = {}
    row_maps: dict[str, dict[int, dict]] = {}
    for subject, type_rows in CONTENT_TYPES.items():
        type_codes = [item["code"] for item in type_rows]
        row_maps[subject] = {}
        for _gid, number, label in grade_rows:
            row_maps[subject][number] = {
                "grade": number,
                "grade_label": label,
                "counts": {code: 0 for code in type_codes},
                "total": 0,
            }
        subjects[subject] = {
            "subject": subject,
            "label": SUBJECT_LABELS[subject],
            "types": type_rows,
            "rows": [],
            "totals": {"counts": {code: 0 for code in type_codes}, "total": 0},
            "total": 0,
        }

    def add(subject: str, grade_id, content_type: str) -> None:
        if subject not in row_maps:
            return
        grade_number = grade_map.get(grade_id, 0)
        if grade_number not in row_maps[subject]:
            row_maps[subject][grade_number] = {
                "grade": 0,
                "grade_label": "未分年级",
                "counts": {item["code"]: 0 for item in CONTENT_TYPES[subject]},
                "total": 0,
            }
        if content_type not in row_maps[subject][grade_number]["counts"]:
            return
        row_maps[subject][grade_number]["counts"][content_type] += 1
        row_maps[subject][grade_number]["total"] += 1
        subjects[subject]["totals"]["counts"][content_type] += 1
        subjects[subject]["totals"]["total"] += 1
        subjects[subject]["total"] += 1

    for grade_id, question_type in db.query(MathWordProblem.grade_id, MathWordProblem.question_type).all():
        content_type = QUESTION_TYPE_TO_MATH_TYPE.get(str(question_type or "").strip(), "word_problem")
        add("math", grade_id, content_type)

    for grade_id, item_type in db.query(ChineseItem.grade_id, ChineseItem.item_type).all():
        add("chinese", grade_id, str(item_type or "").strip())

    for grade_id, item_type in db.query(EnglishItem.grade_id, EnglishItem.item_type).all():
        add("english", grade_id, str(item_type or "").strip())

    for (grade_id,) in db.query(EnglishExercise.grade_id).all():
        add("english", grade_id, "exercise")

    for grade_id, subject_code in db.query(ReadingPassage.grade_id, ReadingPassage.subject_code).all():
        subject = str(subject_code or "").strip().lower()
        if subject in ("chinese", "english"):
            add(subject, grade_id, "reading")

    for grade_id, subject_code, genre in db.query(
        WritingTask.grade_id, WritingTask.subject_code, WritingTask.genre
    ).all():
        subject = "english" if is_english_writing(subject_code, genre) else "chinese"
        add(subject, grade_id, "writing")

    for subject in CONTENT_TYPES:
        ordered_rows = [
            row_maps[subject][number]
            for number in sorted(row_maps[subject], key=lambda value: (value == 0, value))
        ]
        subjects[subject]["rows"] = ordered_rows

    return {
        "total": sum(subjects[subject]["total"] for subject in subjects),
        "subjects": subjects,
        "grades": [{"grade": number, "label": label} for _gid, number, label in grade_rows],
        "provenance": list(VALID_PROVENANCE),
    }


@router.get("/content/stats")
def admin_content_stats(
    admin: Admin = Depends(require_permission("content.read")),
    db: Session = Depends(get_db),
):
    return _content_stats(db)


def _model_for_type(subject: str, content_type: str):
    if subject == "math":
        return MathWordProblem
    if subject == "chinese":
        if content_type == "reading":
            return ReadingPassage
        if content_type == "writing":
            return WritingTask
        return ChineseItem
    if content_type == "reading":
        return ReadingPassage
    if content_type == "writing":
        return WritingTask
    if content_type == "exercise":
        return EnglishExercise
    return EnglishItem


def _lookup_row(db: Session, subject: str, content_type: str, item_id: int):
    model = _model_for_type(subject, content_type)
    row = db.query(model).filter_by(id=item_id).first()
    if row is None:
        return None
    if model is MathWordProblem:
        expected = MATH_TYPE_TO_QUESTION_TYPE[content_type]
        actual = str(row.question_type or "").strip()
        mapped = QUESTION_TYPE_TO_MATH_TYPE.get(actual, "word_problem")
        if mapped != content_type or (content_type == "word_problem" and actual != expected and mapped != "word_problem"):
            return None
    elif model is ChineseItem:
        if content_type in {"reading", "writing"} or str(row.item_type or "") != content_type:
            return None
    elif model is EnglishItem:
        if content_type in {"reading", "writing", "exercise"} or str(row.item_type or "") != content_type:
            return None
    elif model is EnglishExercise:
        if content_type != "exercise" or subject != "english":
            return None
    elif model is ReadingPassage:
        expected_subject = subject
        if content_type != "reading" or str(row.subject_code or "").strip().lower() != expected_subject:
            return None
    elif model is WritingTask:
        is_english = is_english_writing(getattr(row, "subject_code", None), getattr(row, "genre", None))
        if content_type != "writing" or is_english != (subject == "english"):
            return None
    return row


def _apply_content_filters(query, model, keyword: str | None):
    if not keyword:
        return query
    pattern = f"%{keyword.strip()}%"
    if model is MathWordProblem:
        return query.filter(or_(MathWordProblem.stem.ilike(pattern), MathWordProblem.answer.ilike(pattern)))
    if model is ChineseItem:
        return query.filter(or_(ChineseItem.title.ilike(pattern), ChineseItem.content.ilike(pattern)))
    if model is EnglishItem:
        return query.filter(or_(EnglishItem.english_text.ilike(pattern), EnglishItem.chinese_meaning.ilike(pattern)))
    if model is EnglishExercise:
        return query.filter(or_(EnglishExercise.prompt.ilike(pattern), EnglishExercise.answer.ilike(pattern)))
    if model is ReadingPassage:
        return query.filter(or_(ReadingPassage.title.ilike(pattern), ReadingPassage.body.ilike(pattern)))
    if model is WritingTask:
        return query.filter(or_(WritingTask.title_or_prompt.ilike(pattern), WritingTask.requirements.ilike(pattern)))
    return query


def _row_fields(subject: str, content_type: str, row) -> dict:
    if subject == "math":
        return {
            "stem": row.stem,
            "answer": row.answer,
            "explanation": row.explanation,
            "question_type": row.question_type,
            "difficulty": row.difficulty,
            "knowledge_point": row.knowledge_point,
            "knowledge_tags": row.knowledge_tags or [],
            "options_json": row.options_json,
            "sort_order": row.sort_order,
            "semester": row.semester,
            "unit_name": row.unit_name,
        }
    if subject == "chinese" and content_type not in {"reading", "writing"}:
        return {
            "title": row.title,
            "lesson_name": row.lesson_name,
            "content": row.content,
            "pinyin": row.pinyin,
            "annotation": row.annotation,
            "character_category": row.character_category,
            "radical": row.radical,
            "stroke_count": row.stroke_count,
            "structure": row.structure,
            "stroke_order": row.stroke_order,
            "words_json": row.words_json or [],
            "sort_order": row.sort_order,
            "dictation_prompt": row.dictation_prompt,
            "memorize_scope": row.memorize_scope,
            "prompt_mode": row.prompt_mode,
            "semester": row.semester,
            "unit_name": row.unit_name,
        }
    if subject == "english" and content_type not in {"reading", "writing", "exercise"}:
        return {
            "english_text": row.english_text,
            "chinese_meaning": row.chinese_meaning,
            "phonetic": row.phonetic,
            "part_of_speech": row.part_of_speech,
            "example_sentence": row.example_sentence,
            "plural_form": row.plural_form,
            "past_form": row.past_form,
            "semester": row.semester,
            "unit_name": row.unit_name,
        }
    if content_type == "exercise":
        return {
            "exercise_type": row.exercise_type,
            "prompt": row.prompt,
            "answer": row.answer,
            "explanation": row.explanation,
            "difficulty": row.difficulty,
            "semester": row.semester,
            "unit_name": row.unit_name,
        }
    if content_type == "reading":
        return {
            "title": row.title,
            "body": row.body,
            "passage_code": row.passage_code,
            "genre": row.genre,
            "difficulty": row.difficulty,
            "semester": row.semester,
            "unit_name": row.unit_name,
        }
    return {
        "title_or_prompt": row.title_or_prompt,
        "genre": row.genre,
        "requirements": row.requirements,
        "suggested_length": row.suggested_length,
        "writing_lines": row.writing_lines,
        "outline_tips": row.outline_tips,
        "rubric": row.rubric,
        "picture_prompt": row.picture_prompt,
        "semester": row.semester,
        "unit_name": row.unit_name,
    }


def _row_title_summary(subject: str, content_type: str, row) -> tuple[str, str]:
    if subject == "math":
        return _snippet(row.stem, 48), _snippet(row.stem, 140)
    if subject == "chinese" and content_type not in {"reading", "writing"}:
        return _snippet(row.title or row.content, 48), _snippet(row.content, 140)
    if subject == "english" and content_type not in {"reading", "writing", "exercise"}:
        return _snippet(row.english_text, 48), _snippet(row.chinese_meaning or row.example_sentence, 140)
    if content_type == "exercise":
        return _snippet(row.prompt, 48), _snippet(row.prompt, 140)
    if content_type == "reading":
        return _snippet(row.title, 48), _snippet(row.body, 140)
    return _snippet(row.title_or_prompt, 48), _snippet(
        row.requirements or row.outline_tips or row.genre, 140
    )


def _question_payload(question: ReadingQuestion) -> dict:
    return {
        "id": question.id,
        "question_no": question.question_no,
        "question_type": question.question_type,
        "question_text": question.question_text,
        "options_json": question.options_json,
        "answer": question.answer,
        "explanation": question.explanation,
        "points": question.points,
    }


def _content_payload(
    subject: str,
    content_type: str,
    row,
    grade_map: dict[int, tuple[int, str]],
    *,
    include_questions: bool = False,
) -> dict:
    grade_number, grade_label = grade_map.get(getattr(row, "grade_id", None), (None, "未分年级"))
    title, summary = _row_title_summary(subject, content_type, row)
    payload = {
        "id": row.id,
        "subject": subject,
        "subject_label": SUBJECT_LABELS.get(subject, subject),
        "content_type": content_type,
        "type_label": TYPE_LABELS.get(subject, {}).get(content_type, content_type),
        "title": title,
        "summary": summary,
        "grade": grade_number,
        "grade_label": grade_label,
        "semester": getattr(row, "semester", None),
        "unit_name": getattr(row, "unit_name", None),
        "status": getattr(row, "status", None),
        "source_note": getattr(row, "source_note", None),
        "rights_basis": getattr(row, "rights_basis", None),
        "created_at": _iso(getattr(row, "created_at", None)),
        "updated_at": _iso(getattr(row, "updated_at", None)),
        "fields": _json_safe(_row_fields(subject, content_type, row)),
    }
    if include_questions and content_type == "reading":
        questions = (
            []
            if getattr(row, "id", None) is None
            else []
        )
        payload["questions"] = questions
    return payload


def _content_list_query(db: Session, subject: str, content_type: str, grade_id, semester):
    model = _model_for_type(subject, content_type)
    query = db.query(model)
    if model is MathWordProblem:
        question_type = MATH_TYPE_TO_QUESTION_TYPE[content_type]
        query = query.filter_by(question_type=question_type)
    elif model is ChineseItem:
        query = query.filter_by(item_type=content_type)
    elif model is EnglishItem:
        query = query.filter_by(item_type=content_type)
    elif model is ReadingPassage:
        query = query.filter_by(subject_code=subject)
    if grade_id is not None and hasattr(model, "grade_id"):
        query = query.filter_by(grade_id=grade_id)
    if semester in ("上册", "下册") and hasattr(model, "semester"):
        query = query.filter_by(semester=semester)
    return model, query


@router.get("/content")
def admin_content_list(
    subject: str = Query(default="math", pattern="^(math|chinese|english)$"),
    content_type: str | None = Query(default=None),
    grade: int = Query(default=1, ge=1, le=6),
    semester: str = Query(default="上册", pattern="^(上册|下册|全部)$"),
    keyword: str | None = Query(default=None, max_length=100),
    status: str | None = Query(default=None, pattern="^(draft|review|published|disabled)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=50),
    admin: Admin = Depends(require_permission("content.read")),
    db: Session = Depends(get_db),
):
    content_type = _content_types_or_404(subject, content_type)
    grade_rows = _grade_rows(db)
    grade_map = {grade_id: (number, label) for grade_id, number, label in grade_rows}
    grade_row = next((row for row in grade_rows if row[1] == grade), None)
    if grade_row is None:
        return {
            "items": [],
            "total": 0,
            "page": page,
            "page_size": page_size,
            "pages": 0,
            "filters": {
                "subject": subject,
                "content_type": content_type,
                "grade": grade,
                "semester": semester,
            },
        }

    model, query = _content_list_query(
        db, subject, content_type, grade_row[0], None if semester == "全部" else semester
    )
    if status:
        query = query.filter_by(status=status)
    query = _apply_content_filters(query, model, keyword)
    query = query.order_by(model.id.asc())

    if model is WritingTask:
        rows = [
            row
            for row in query.all()
            if is_english_writing(getattr(row, "subject_code", None), getattr(row, "genre", None))
            == (subject == "english")
        ]
        total = len(rows)
        start = (page - 1) * page_size
        page_rows = rows[start : start + page_size]
    else:
        total = query.count()
        page_rows = query.offset((page - 1) * page_size).limit(page_size).all()

    items = [
        _content_payload(subject, content_type, row, grade_map)
        for row in page_rows
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": math.ceil(total / page_size) if total else 0,
        "filters": {
            "subject": subject,
            "content_type": content_type,
            "grade": grade,
            "semester": semester,
        },
    }


@router.get("/content/{subject}/{content_type}/{item_id}")
def admin_content_detail(
    subject: str,
    content_type: str,
    item_id: int,
    admin: Admin = Depends(require_permission("content.read")),
    db: Session = Depends(get_db),
):
    _content_types_or_404(subject, content_type)
    row = _lookup_row(db, subject, content_type, item_id)
    if row is None:
        raise HTTPException(status_code=404, detail="资料不存在或与题型不匹配")
    grade_rows = _grade_rows(db)
    grade_map = {grade_id: (number, label) for grade_id, number, label in grade_rows}
    payload = _content_payload(subject, content_type, row, grade_map, include_questions=True)
    if content_type == "reading":
        questions = (
            db.query(ReadingQuestion)
            .filter_by(passage_id=row.id)
            .order_by(ReadingQuestion.question_no, ReadingQuestion.id)
            .all()
        )
        payload["questions"] = [_question_payload(question) for question in questions]
    return payload


def _grade_id_for_number(db: Session, grade_number: int) -> int:
    grade = db.query(Grade).filter_by(grade_number=grade_number).first()
    if grade is None:
        raise HTTPException(status_code=422, detail=f"年级 {grade_number} 尚未配置")
    return grade.id


def _parse_int(value, label: str, minimum: int | None = None, maximum: int | None = None) -> int | None:
    if value is None or value == "":
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail=f"{label}必须为整数")
    if minimum is not None and number < minimum:
        raise HTTPException(status_code=422, detail=f"{label}不能小于 {minimum}")
    if maximum is not None and number > maximum:
        raise HTTPException(status_code=422, detail=f"{label}不能大于 {maximum}")
    return number


def _parse_words(value):
    if value is None:
        return None
    if isinstance(value, list):
        words = [_optional_text(item) for item in value]
        return [item for item in words if item] or None
    text = str(value).strip()
    if not text:
        return None
    if text.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list):
            words = [_optional_text(item) for item in parsed]
            return [item for item in words if item] or None
    parts = [part.strip() for part in text.replace("，", ",").replace("、", ",").replace(";", ",").split(",")]
    return [part for part in parts if part] or None


def _apply_common_fields(db: Session, row, fields: dict) -> None:
    if "grade" in fields:
        grade_number = _parse_int(fields.get("grade"), "年级", 1, 6)
        if grade_number is not None:
            row.grade_id = _grade_id_for_number(db, grade_number)
    if "semester" in fields:
        semester = _optional_text(fields.get("semester"))
        if semester not in (None, "上册", "下册"):
            raise HTTPException(status_code=422, detail="册次仅支持上册或下册")
        row.semester = semester
    if "unit_name" in fields:
        row.unit_name = _optional_text(fields.get("unit_name"), 120)
    if "status" in fields:
        status_value = _optional_text(fields.get("status"))
        if status_value not in VALID_STATUSES:
            raise HTTPException(status_code=422, detail="资料状态无效")
        row.status = status_value
    if "rights_basis" in fields:
        provenance = _optional_text(fields.get("rights_basis"))
        if provenance not in VALID_PROVENANCE:
            raise HTTPException(status_code=422, detail="授权依据仅支持：用户提供、原创生成、网上搜索")
        row.rights_basis = provenance
    if "source_note" in fields:
        row.source_note = _optional_text(fields.get("source_note"))


def _require_text(fields: dict, key: str, label: str) -> str | None:
    if key not in fields:
        return None
    text = _optional_text(fields.get(key))
    if not text:
        raise HTTPException(status_code=422, detail=f"{label}不能为空")
    return text


def _apply_type_fields(subject: str, content_type: str, row, fields: dict) -> None:
    if subject == "math":
        stem = _require_text(fields, "stem", "题干")
        if stem is not None:
            row.stem = stem
        if "answer" in fields:
            row.answer = _optional_text(fields.get("answer"))
        if "explanation" in fields:
            row.explanation = _optional_text(fields.get("explanation"))
        if "difficulty" in fields:
            difficulty = _optional_text(fields.get("difficulty"))
            if difficulty not in (None, "basic", "intermediate", "advanced"):
                raise HTTPException(status_code=422, detail="难度仅支持 basic、intermediate 或 advanced")
            row.difficulty = difficulty
        if "knowledge_point" in fields:
            row.knowledge_point = _optional_text(fields.get("knowledge_point"), 120)
        if "knowledge_tags" in fields:
            row.knowledge_tags = _parse_words(fields.get("knowledge_tags")) or []
        if "options_json" in fields:
            options = fields.get("options_json")
            if isinstance(options, str):
                options = options.strip()
                if not options:
                    options = None
                else:
                    try:
                        options = json.loads(options)
                    except json.JSONDecodeError:
                        raise HTTPException(status_code=422, detail="选项必须为合法 JSON")
            row.options_json = options
        if "sort_order" in fields:
            row.sort_order = _parse_int(fields.get("sort_order"), "排序") or 0
        row.updated_at = _utcnow()
        return

    if subject == "chinese" and content_type not in {"reading", "writing"}:
        for key, label in (("title", "标题"), ("lesson_name", "课文"), ("pinyin", "拼音"), ("annotation", "注释")):
            if key in fields:
                setattr(row, key, _optional_text(fields.get(key)))
        content = _require_text(fields, "content", "内容")
        if content is not None:
            row.content = content
        if "character_category" in fields:
            category = _optional_text(fields.get("character_category"))
            mapping = {
                "一类字": "category_1", "二类字": "category_2",
                "一类": "category_1", "二类": "category_2",
            }
            category = mapping.get(category, category)
            if category not in (None, "category_1", "category_2"):
                raise HTTPException(status_code=422, detail="生字类别仅支持一类字或二类字")
            row.character_category = category
        if "radical" in fields:
            row.radical = _optional_text(fields.get("radical"), 40)
        if "stroke_count" in fields:
            row.stroke_count = _parse_int(fields.get("stroke_count"), "笔画数", 1, 64)
        if "structure" in fields:
            row.structure = _optional_text(fields.get("structure"), 40)
        if "stroke_order" in fields:
            row.stroke_order = _optional_text(fields.get("stroke_order"))
        if "words_json" in fields:
            row.words_json = _parse_words(fields.get("words_json"))
        if "sort_order" in fields:
            row.sort_order = _parse_int(fields.get("sort_order"), "排序") or 0
        for key in ("dictation_prompt", "memorize_scope"):
            if key in fields:
                setattr(row, key, _optional_text(fields.get(key)))
        if "prompt_mode" in fields:
            row.prompt_mode = _optional_text(fields.get("prompt_mode"), 30)
        row.updated_at = _utcnow()
        return

    if subject == "english" and content_type not in {"reading", "writing", "exercise"}:
        text = _require_text(fields, "english_text", "英文内容")
        if text is not None:
            row.english_text = text
        for key in ("chinese_meaning", "phonetic", "part_of_speech", "example_sentence", "plural_form", "past_form"):
            if key in fields:
                setattr(row, key, _optional_text(fields.get(key)))
        row.updated_at = _utcnow()
        return

    if content_type == "exercise":
        exercise_type = _require_text(fields, "exercise_type", "练习类型")
        if exercise_type is not None:
            row.exercise_type = exercise_type
        prompt = _require_text(fields, "prompt", "题干")
        if prompt is not None:
            row.prompt = prompt
        for key in ("answer", "explanation"):
            if key in fields:
                setattr(row, key, _optional_text(fields.get(key)))
        if "difficulty" in fields:
            row.difficulty = _optional_text(fields.get("difficulty"), 20)
        return

    if content_type == "reading":
        title = _require_text(fields, "title", "阅读标题")
        if title is not None:
            row.title = title
        body = _require_text(fields, "body", "阅读正文")
        if body is not None:
            row.body = body
        for key in ("genre", "difficulty"):
            if key in fields:
                setattr(row, key, _optional_text(fields.get(key)))
        return

    title_or_prompt = _require_text(fields, "title_or_prompt", "写作题目")
    if title_or_prompt is not None:
        row.title_or_prompt = title_or_prompt
    genre = _require_text(fields, "genre", "写作类型")
    if genre is not None:
        row.genre = genre
    for key in ("requirements", "suggested_length", "outline_tips", "rubric", "picture_prompt"):
        if key in fields:
            setattr(row, key, _optional_text(fields.get(key)))
    if "writing_lines" in fields:
        row.writing_lines = _parse_int(fields.get("writing_lines"), "写作行数", 1, 200)


def _sync_v12_link(db: Session, legacy_table: str, row) -> None:
    links = (
        db.query(V12Content)
        .filter_by(legacy_table=legacy_table, legacy_id=row.id)
        .all()
    )
    if not links:
        return
    grade = db.query(Grade).filter_by(id=getattr(row, "grade_id", None)).first() if getattr(row, "grade_id", None) else None
    for content in links:
        content.status = getattr(row, "status", content.status)
        content.grade_id = getattr(row, "grade_id", content.grade_id)
        content.semester = getattr(row, "semester", content.semester)
        if grade is not None:
            content.grade_id = grade.id
        if hasattr(row, "rights_basis"):
            content.rights_basis = row.rights_basis or content.rights_basis
        if hasattr(row, "source_note"):
            content.source_note = row.source_note
        payload = dict(content.payload or {})
        if legacy_table == "math_word_problems":
            payload.update({
                "question_type": row.question_type,
                "question_text": row.stem,
                "answer_text": row.answer,
                "explanation": row.explanation,
                "difficulty": row.difficulty,
                "knowledge_points": row.knowledge_point,
                "semester": row.semester,
            })
        elif legacy_table == "chinese_items":
            payload.update({
                "content_type": row.item_type,
                "title": row.title,
                "character": row.content if row.item_type == "character" else payload.get("character"),
                "word": row.content if row.item_type == "word" else payload.get("word"),
                "body": row.content if row.item_type in {"poem", "article"} else payload.get("body"),
                "pinyin": row.pinyin,
                "meaning": row.annotation,
                "semester": row.semester,
            })
        elif legacy_table == "english_items":
            payload.update({
                "word": row.english_text if row.item_type == "word" else payload.get("word"),
                "phrase": row.english_text if row.item_type == "phrase" else payload.get("phrase"),
                "pattern_template": row.english_text if row.item_type == "sentence" else payload.get("pattern_template"),
                "meaning_cn": row.chinese_meaning,
                "phonetic": row.phonetic,
                "semester": row.semester,
            })
        elif legacy_table == "english_exercises":
            payload.update({
                "question_type": row.exercise_type,
                "question_text": row.prompt,
                "answer": row.answer,
                "explanation": row.explanation,
                "semester": row.semester,
            })
        elif legacy_table == "reading_passages":
            payload.update({
                "title": row.title,
                "body": row.body,
                "genre": row.genre,
                "semester": row.semester,
            })
        elif legacy_table == "writing_tasks":
            payload.update({
                "title": row.title_or_prompt,
                "writing_type": row.genre,
                "requirements": row.requirements,
                "semester": row.semester,
            })
        content.payload = payload
        content.updated_at = _utcnow()


def _replace_reading_questions(db: Session, passage: ReadingPassage, raw_questions) -> None:
    if not isinstance(raw_questions, list):
        raise HTTPException(status_code=422, detail="阅读题目必须为列表")
    normalized = []
    seen_numbers = set()
    for index, item in enumerate(raw_questions, start=1):
        if not isinstance(item, dict):
            raise HTTPException(status_code=422, detail=f"第 {index} 道阅读题目格式不正确")
        question_no = _parse_int(item.get("question_no"), "题号", 1) or index
        if question_no in seen_numbers:
            raise HTTPException(status_code=422, detail=f"阅读题号 {question_no} 重复")
        seen_numbers.add(question_no)
        question_text = _optional_text(item.get("question_text"))
        if not question_text:
            raise HTTPException(status_code=422, detail=f"第 {question_no} 题题干不能为空")
        options = item.get("options_json")
        if isinstance(options, str):
            options = options.strip()
            if not options:
                options = None
            else:
                try:
                    options = json.loads(options)
                except json.JSONDecodeError:
                    raise HTTPException(status_code=422, detail=f"第 {question_no} 题选项必须为合法 JSON")
        normalized.append(
            {
                "question_no": question_no,
                "question_type": _optional_text(item.get("question_type")) or "阅读理解",
                "question_text": question_text,
                "options_json": options,
                "answer": _optional_text(item.get("answer")),
                "explanation": _optional_text(item.get("explanation")),
                "points": _parse_int(item.get("points"), "分值", 0),
            }
        )

    old_questions = db.query(ReadingQuestion).filter_by(passage_id=passage.id).all()
    old_ids = [question.id for question in old_questions]
    if old_ids:
        linked = (
            db.query(V12Content)
            .filter(V12Content.legacy_table == "reading_questions", V12Content.legacy_id.in_(old_ids))
            .all()
        )
        for content in linked:
            content.legacy_table = None
            content.legacy_id = None
            content.status = "disabled"
        db.query(ReadingQuestion).filter_by(passage_id=passage.id).delete(synchronize_session=False)
    for item in normalized:
        db.add(ReadingQuestion(passage_id=passage.id, **item))


def _audit_fields(subject: str, content_type: str, row) -> dict:
    data = {
        "id": row.id,
        "grade_id": getattr(row, "grade_id", None),
        "semester": getattr(row, "semester", None),
        "unit_name": getattr(row, "unit_name", None),
        "status": getattr(row, "status", None),
        "source_note": getattr(row, "source_note", None),
        "rights_basis": getattr(row, "rights_basis", None),
        "fields": _row_fields(subject, content_type, row),
    }
    return _json_safe(data)


@router.patch("/content/{subject}/{content_type}/{item_id}")
def admin_content_update(
    subject: str,
    content_type: str,
    item_id: int,
    payload: dict,
    admin: Admin = Depends(require_permission("content.write")),
    db: Session = Depends(get_db),
):
    _content_types_or_404(subject, content_type)
    row = _lookup_row(db, subject, content_type, item_id)
    if row is None:
        raise HTTPException(status_code=404, detail="资料不存在或与题型不匹配")
    raw_fields = payload.get("fields") if isinstance(payload.get("fields"), dict) else None
    fields = raw_fields if raw_fields is not None else {
        key: value for key, value in payload.items() if key != "questions"
    }
    before = _audit_fields(subject, content_type, row)
    _apply_common_fields(db, row, fields)
    _apply_type_fields(subject, content_type, row, fields)

    if content_type == "reading" and "questions" in payload:
        _replace_reading_questions(db, row, payload.get("questions"))

    legacy_table = _model_for_type(subject, content_type).__tablename__
    _sync_v12_link(db, legacy_table, row)
    after = _audit_fields(subject, content_type, row)
    entity_type = f"{subject}:{content_type}"
    db.add(
        ContentAuditLog(
            entity_type=entity_type,
            entity_id=row.id,
            action="updated",
            before_json=before,
            after_json=after,
            operator_admin_id=admin.id,
            created_at=_utcnow(),
        )
    )
    db.add(
        AdminAuditLog(
            admin_id=admin.id,
            action="content.updated",
            target_type=entity_type,
            target_id=str(row.id),
            details={"subject": subject, "content_type": content_type},
            created_at=_utcnow(),
        )
    )
    db.commit()
    db.refresh(row)

    grade_rows = _grade_rows(db)
    grade_map = {grade_id: (number, label) for grade_id, number, label in grade_rows}
    result = _content_payload(subject, content_type, row, grade_map, include_questions=True)
    if content_type == "reading":
        questions = (
            db.query(ReadingQuestion)
            .filter_by(passage_id=row.id)
            .order_by(ReadingQuestion.question_no, ReadingQuestion.id)
            .all()
        )
        result["questions"] = [_question_payload(question) for question in questions]
    return result


@router.delete("/content/{subject}/{content_type}/{item_id}")
def admin_content_delete(
    subject: str,
    content_type: str,
    item_id: int,
    admin: Admin = Depends(require_permission("content.write")),
    db: Session = Depends(get_db),
):
    _content_types_or_404(subject, content_type)
    row = _lookup_row(db, subject, content_type, item_id)
    if row is None:
        raise HTTPException(status_code=404, detail="资料不存在或与题型不匹配")

    legacy_table = _model_for_type(subject, content_type).__tablename__
    before = _audit_fields(subject, content_type, row)
    linked = (
        db.query(V12Content)
        .filter_by(legacy_table=legacy_table, legacy_id=row.id)
        .all()
    )
    for content in linked:
        content.legacy_table = None
        content.legacy_id = None
        content.status = "disabled"
        content.updated_at = _utcnow()

    if content_type == "reading":
        questions = db.query(ReadingQuestion).filter_by(passage_id=row.id).all()
        question_ids = [question.id for question in questions]
        if question_ids:
            question_links = (
                db.query(V12Content)
                .filter(V12Content.legacy_table == "reading_questions", V12Content.legacy_id.in_(question_ids))
                .all()
            )
            for content in question_links:
                content.legacy_table = None
                content.legacy_id = None
                content.status = "disabled"
                content.updated_at = _utcnow()
            db.query(ReadingQuestion).filter_by(passage_id=row.id).delete(synchronize_session=False)

    db.delete(row)
    entity_type = f"{subject}:{content_type}"
    db.add(
        ContentAuditLog(
            entity_type=entity_type,
            entity_id=item_id,
            action="deleted",
            before_json=before,
            after_json=None,
            operator_admin_id=admin.id,
            created_at=_utcnow(),
        )
    )
    db.add(
        AdminAuditLog(
            admin_id=admin.id,
            action="content.deleted",
            target_type=entity_type,
            target_id=str(item_id),
            details={"subject": subject, "content_type": content_type},
            created_at=_utcnow(),
        )
    )
    db.commit()
    return {
        "id": item_id,
        "subject": subject,
        "content_type": content_type,
        "deleted": True,
        "message": "资料已删除",
    }


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

USER_SORT_FIELDS = {
    "user",
    "nickname",
    "gender",
    "age",
    "region",
    "device_model",
    "visit_count",
    "print_count",
    "last_active_at",
    "created_at",
}


@router.get("/users")
def admin_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=10, ge=1, le=100),
    sort_by: str = Query(default="created_at"),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    keyword: str | None = Query(default=None, max_length=100),
    admin: Admin = Depends(require_permission("users.read")),
    db: Session = Depends(get_db),
):
    if sort_by not in USER_SORT_FIELDS:
        raise HTTPException(status_code=422, detail="不支持的排序字段")

    visit_sub = (
        db.query(
            MiniUserVisit.user_id.label("user_id"),
            func.count(MiniUserVisit.id).label("visit_count"),
        )
        .group_by(MiniUserVisit.user_id)
        .subquery()
    )
    print_sub = (
        db.query(
            PrintJob.user_id.label("user_id"),
            func.count(PrintJob.id).label("print_count"),
        )
        .filter(
            PrintJob.user_id.isnot(None),
            PrintJob.status.in_(("completed", "expired")),
        )
        .group_by(PrintJob.user_id)
        .subquery()
    )
    visit_count_expr = func.coalesce(visit_sub.c.visit_count, 0)
    print_count_expr = func.coalesce(print_sub.c.print_count, 0)

    base = (
        db.query(
            User,
            visit_count_expr.label("visit_count"),
            print_count_expr.label("print_count"),
        )
        .outerjoin(visit_sub, visit_sub.c.user_id == User.id)
        .outerjoin(print_sub, print_sub.c.user_id == User.id)
        .filter(User.status != "deleted")
    )
    if keyword and keyword.strip():
        text = keyword.strip()
        pattern = f"%{text}%"
        conditions = [
            User.nickname.ilike(pattern),
            User.gender.ilike(pattern),
            User.region.ilike(pattern),
            User.device_model.ilike(pattern),
        ]
        if text.isdigit():
            conditions.append(User.id == int(text))
        base = base.filter(or_(*conditions))

    total = base.order_by(None).count()
    sort_columns = {
        "user": func.coalesce(User.nickname, ""),
        "nickname": func.coalesce(User.nickname, ""),
        "gender": func.coalesce(User.gender, ""),
        "age": User.age,
        "region": func.coalesce(User.region, ""),
        "device_model": func.coalesce(User.device_model, ""),
        "visit_count": visit_count_expr,
        "print_count": print_count_expr,
        "last_active_at": User.last_active_at,
        "created_at": User.created_at,
    }
    order_column = sort_columns[sort_by]
    if sort_order == "desc":
        order_expr = order_column.desc().nullslast()
    else:
        order_expr = order_column.asc().nullslast()
    rows = (
        base.order_by(order_expr, User.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    items = []
    for user, visit_count, print_count in rows:
        items.append(
            {
                "id": user.id,
                "user_label": user.nickname or f"用户 {user.id:04d}",
                "nickname": user.nickname,
                "gender": user.gender or "未设置",
                "age": user.age,
                "region": user.region or "未填写",
                "device_model": user.device_model or "未知设备",
                "visit_count": int(visit_count or 0),
                "print_count": int(print_count or 0),
                "last_active_at": _iso(user.last_active_at),
                "created_at": _iso(user.created_at),
            }
        )
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": math.ceil(total / page_size) if total else 0,
        "sort_by": sort_by,
        "sort_order": sort_order,
    }
