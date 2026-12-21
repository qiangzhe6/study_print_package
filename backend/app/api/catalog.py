from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.curriculum.outline import (
    CONTENT_TYPE_LABELS,
    GRADES,
    PROVENANCE_ORIGINAL,
    PROVENANCE_USER,
    PROVENANCE_WEB,
    SEMESTERS,
    SUBJECTS,
    is_english_writing,
)
from app.db import get_db
from app.models.models import (
    ChineseItem,
    CurriculumUnit,
    EnglishExercise,
    EnglishItem,
    Grade,
    MathWordProblem,
    ReadingPassage,
    ReadingQuestion,
    WritingTask,
)

router = APIRouter(prefix="/api/v1/mini", tags=["mini-catalog"])

def _is_english_writing(task: WritingTask) -> bool:
    return is_english_writing(getattr(task, "subject_code", None), getattr(task, "genre", None))


def _published_count(db: Session, model, **filters) -> int:
    return len(db.query(model).filter_by(status="published", **filters).all())


def _content_type_payload() -> list[dict]:
    items: list[dict] = []
    for subject, rows in CONTENT_TYPE_LABELS.items():
        for code, label in rows:
            items.append({"subject": subject, "code": code, "label": label})
    return items


def _coverage(db: Session, grade_row: Grade) -> list[dict]:
    coverage: list[dict] = []
    for semester in SEMESTERS:
        counts = {
            "math": {
                "word_problem": _published_count(
                    db, MathWordProblem, grade_id=grade_row.id, semester=semester
                ),
                "calculation": len(
                    db.query(MathWordProblem)
                    .filter_by(status="published", grade_id=grade_row.id, semester=semester, question_type="计算练习")
                    .all()
                ),
            },
            "chinese": {
                "character": _published_count(db, ChineseItem, grade_id=grade_row.id, semester=semester, item_type="character"),
                "word": _published_count(db, ChineseItem, grade_id=grade_row.id, semester=semester, item_type="word"),
                "dictation": _published_count(db, ChineseItem, grade_id=grade_row.id, semester=semester, item_type="dictation"),
                "poem": _published_count(db, ChineseItem, grade_id=grade_row.id, semester=semester, item_type="poem"),
                "article": _published_count(db, ChineseItem, grade_id=grade_row.id, semester=semester, item_type="article"),
                "reading": _published_count(db, ReadingPassage, grade_id=grade_row.id, semester=semester, subject_code="chinese"),
                "writing": len(
                    [
                        task
                        for task in db.query(WritingTask)
                        .filter_by(status="published", grade_id=grade_row.id, semester=semester)
                        .all()
                        if not _is_english_writing(task)
                    ]
                ),
            },
            "english": {
                "word": _published_count(db, EnglishItem, grade_id=grade_row.id, semester=semester, item_type="word"),
                "phrase": _published_count(db, EnglishItem, grade_id=grade_row.id, semester=semester, item_type="phrase"),
                "sentence": _published_count(db, EnglishItem, grade_id=grade_row.id, semester=semester, item_type="sentence"),
                "exercise": _published_count(db, EnglishExercise, grade_id=grade_row.id, semester=semester),
                "reading": _published_count(db, ReadingPassage, grade_id=grade_row.id, semester=semester, subject_code="english"),
                "writing": len(
                    [
                        task
                        for task in db.query(WritingTask)
                        .filter_by(status="published", grade_id=grade_row.id, semester=semester)
                        .all()
                        if _is_english_writing(task)
                    ]
                ),
            },
        }
        coverage.append({"semester": semester, "subjects": counts})
    return coverage


@router.get("/print-config/templates")
def mini_print_templates():
    from app.services.print_config import V12_PRINT_TEMPLATES
    return {
        "page_size": "A4",
        "color_mode": "black_white",
        "subjects": V12_PRINT_TEMPLATES,
    }


@router.post("/print-config/normalize")
def normalize_print_config(payload: dict):
    from app.services.print_config import normalize_v12_print_config
    try:
        return normalize_v12_print_config(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/catalog")
def mini_catalog(grade: int | None = Query(default=None, ge=1, le=6), db: Session = Depends(get_db)):
    grades = db.query(Grade).order_by(Grade.grade_number).all()
    payload = {
        "grades": [{"grade": row.grade_number, "label": row.display_name} for row in grades],
        "subjects": SUBJECTS,
        "semesters": SEMESTERS,
        "content_types": _content_type_payload(),
        "provenance": [
            {"code": PROVENANCE_USER, "label": "用户提供的真实资料（PDF/文档提取）"},
            {"code": PROVENANCE_ORIGINAL, "label": "平台原创整理或生成，答案已校验"},
            {"code": PROVENANCE_WEB, "label": "网上检索并标注来源的授权资料"},
        ],
        "grade_plan": GRADES,
    }
    if grade is not None:
        grade_row = next((row for row in grades if row.grade_number == grade), None)
        if grade_row is None:
            raise HTTPException(status_code=404, detail="年级尚未配置")
        payload["grade"] = grade
        payload["coverage"] = _coverage(db, grade_row)
        units = (
            db.query(CurriculumUnit)
            .filter_by(status="published", grade_id=grade_row.id)
            .all()
        )
        payload["unit_counts"] = {}
        for semester in SEMESTERS:
            payload["unit_counts"][semester] = {
                subject: len(
                    [
                        row
                        for row in units
                        if row.semester == semester and row.subject_code == subject
                    ]
                )
                for subject in ("math", "chinese", "english")
            }
    return payload


@router.get("/curriculum/units")
def list_curriculum_units(
    subject: str | None = Query(default=None, pattern="^(math|chinese|english)$"),
    grade: int | None = Query(default=None, ge=1, le=6),
    semester: str | None = Query(default=None, pattern="^(上册|下册)$"),
    db: Session = Depends(get_db),
):
    grades = db.query(Grade).all()
    grade_by_id = {row.id: row.grade_number for row in grades}
    grade_by_number = {row.grade_number: row for row in grades}
    query = db.query(CurriculumUnit).filter_by(status="published")
    if subject:
        query = query.filter_by(subject_code=subject)
    if grade is not None:
        grade_row = grade_by_number.get(grade)
        if grade_row is None:
            return {"items": [], "total": 0}
        query = query.filter_by(grade_id=grade_row.id)
    if semester:
        query = query.filter_by(semester=semester)
    units = sorted(
        query.all(),
        key=lambda row: (row.subject_code, grade_by_id.get(row.grade_id, 99), 0 if row.semester == "上册" else 1, row.unit_no, row.id),
    )
    return {
        "items": [
            {
                "id": unit.id,
                "unit_code": unit.unit_code,
                "subject": unit.subject_code,
                "grade": grade_by_id.get(unit.grade_id),
                "semester": unit.semester,
                "unit_no": unit.unit_no,
                "unit_name": unit.unit_name,
                "theme": unit.theme,
                "knowledge_points": unit.knowledge_points or [],
                "source_note": unit.source_note,
                "rights_basis": unit.rights_basis,
            }
            for unit in units
        ],
        "total": len(units),
    }


@router.get("/content")
def mini_content(
    subject: str = Query(pattern="^(math|chinese|english)$"),
    grade: int = Query(ge=1, le=6),
    content_type: str | None = None,
    semester: str | None = Query(default=None, pattern="^(上册|下册)$"),
    unit_name: str | None = None,
    difficulty: str | None = None,
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
):
    grade_row = db.query(Grade).filter_by(grade_number=grade).first()
    if grade_row is None:
        return {"items": [], "total": 0}

    if subject == "math":
        query = db.query(MathWordProblem).filter_by(status="published", grade_id=grade_row.id)
        if content_type:
            if content_type in {"calculation", "计算练习"}:
                query = query.filter_by(question_type="计算练习")
            elif content_type == "word_problem":
                query = query.filter(MathWordProblem.question_type != "计算练习")
            else:
                type_map = {
                    "thinking": "思维综合题",
                    "应用": "应用题",
                }
                query = query.filter_by(question_type=type_map.get(content_type, content_type))
        if semester:
            query = query.filter_by(semester=semester)
        if unit_name:
            query = query.filter_by(unit_name=unit_name)
        if difficulty:
            query = query.filter_by(difficulty=difficulty)
        items = query.order_by(MathWordProblem.sort_order, MathWordProblem.id).limit(limit).all()
        return {
            "items": [
                {
                    "id": item.id,
                    "subject": "math",
                    "content_type": "calculation" if item.question_type == "计算练习" else "word_problem",
                    "title": item.stem[:40],
                    "stem": item.stem,
                    "answer": item.answer,
                    "explanation": item.explanation,
                    "difficulty": item.difficulty,
                    "question_type": item.question_type,
                    "options_json": item.options_json,
                    "knowledge_tags": item.knowledge_tags,
                    "knowledge_point": item.knowledge_point,
                    "semester": item.semester,
                    "unit_name": item.unit_name,
                    "source_note": item.source_note,
                    "rights_basis": item.rights_basis,
                }
                for item in items
            ],
            "total": len(items),
        }

    if content_type == "writing":
        tasks = db.query(WritingTask).filter_by(status="published", grade_id=grade_row.id).all()
        want_english = subject == "english"
        tasks = [task for task in tasks if _is_english_writing(task) == want_english]
        if semester:
            tasks = [task for task in tasks if getattr(task, "semester", None) == semester]
        if unit_name:
            tasks = [task for task in tasks if getattr(task, "unit_name", None) == unit_name]
        tasks = tasks[:limit]
        return {
            "items": [
                {
                    "id": item.id,
                    "subject": "english" if want_english else "chinese",
                    "subject_code": "english" if want_english else "chinese",
                    "content_type": "writing",
                    "genre": item.genre,
                    "title_or_prompt": item.title_or_prompt,
                    "requirements": item.requirements,
                    "suggested_length": item.suggested_length,
                    "writing_lines": item.writing_lines,
                    "outline_tips": item.outline_tips,
                    "picture_prompt": item.picture_prompt,
                    "semester": item.semester,
                    "unit_name": item.unit_name,
                    "source_note": item.source_note,
                    "rights_basis": item.rights_basis,
                }
                for item in tasks
            ],
            "total": len(tasks),
        }

    if content_type == "reading":
        query = db.query(ReadingPassage).filter_by(
            status="published", grade_id=grade_row.id, subject_code=subject
        )
        if semester:
            query = query.filter_by(semester=semester)
        if unit_name:
            query = query.filter_by(unit_name=unit_name)
        passages = query.order_by(ReadingPassage.id).limit(limit).all()
        out = []
        for passage in passages:
            questions = (
                db.query(ReadingQuestion)
                .filter_by(passage_id=passage.id)
                .order_by(ReadingQuestion.question_no)
                .all()
            )
            out.append(
                {
                    "id": passage.id,
                    "subject": passage.subject_code,
                    "content_type": "reading",
                    "passage_code": passage.passage_code,
                    "title": passage.title,
                    "body": passage.body,
                    "genre": passage.genre,
                    "difficulty": passage.difficulty,
                    "semester": passage.semester,
                    "unit_name": passage.unit_name,
                    "source_note": passage.source_note,
                    "rights_basis": passage.rights_basis,
                    "questions": [
                        {
                            "id": q.id,
                            "question_no": q.question_no,
                            "question_type": q.question_type,
                            "question_text": q.question_text,
                            "options_json": q.options_json,
                            "answer": q.answer,
                            "explanation": q.explanation,
                        }
                        for q in questions
                    ],
                }
            )
        return {"items": out, "total": len(out)}

    if subject == "english" and content_type in {"exercise", "语法"}:
        query = db.query(EnglishExercise).filter_by(status="published", grade_id=grade_row.id)
        if semester:
            query = query.filter_by(semester=semester)
        if unit_name:
            query = query.filter_by(unit_name=unit_name)
        exercises = query.order_by(EnglishExercise.id).limit(limit).all()
        return {
            "items": [
                {
                    "id": item.id,
                    "subject": "english",
                    "content_type": "exercise",
                    "exercise_type": item.exercise_type,
                    "prompt": item.prompt,
                    "answer": item.answer,
                    "explanation": item.explanation,
                    "difficulty": item.difficulty,
                    "semester": item.semester,
                    "unit_name": item.unit_name,
                    "source_note": item.source_note,
                    "rights_basis": item.rights_basis,
                }
                for item in exercises
            ],
            "total": len(exercises),
        }

    model = ChineseItem if subject == "chinese" else EnglishItem
    query = db.query(model).filter_by(status="published", grade_id=grade_row.id)
    if content_type:
        query = query.filter_by(item_type=content_type)
    if semester:
        query = query.filter_by(semester=semester)
    if unit_name:
        query = query.filter_by(unit_name=unit_name)
    if subject == "chinese" and difficulty:
        query = query  # difficulty does not apply to characters/words
    items = query.limit(limit).all()
    if subject == "chinese":
        payload = [
            {
                "id": item.id,
                "subject": "chinese",
                "content_type": item.item_type,
                "title": item.title or item.content,
                "lesson_name": item.lesson_name,
                "content": item.content,
                "pinyin": item.pinyin,
                "annotation": item.annotation,
                "character_category": item.character_category,
                "radical": item.radical,
                "stroke_count": item.stroke_count,
                "structure": item.structure,
                "words_json": item.words_json,
                "semester": item.semester,
                "unit_name": item.unit_name,
                "source_note": item.source_note,
                "rights_basis": item.rights_basis,
            }
            for item in items
        ]
    else:
        payload = [
            {
                "id": item.id,
                "subject": "english",
                "content_type": item.item_type,
                "english_text": item.english_text,
                "chinese_meaning": item.chinese_meaning,
                "phonetic": item.phonetic,
                "part_of_speech": item.part_of_speech,
                "example_sentence": item.example_sentence,
                "plural_form": item.plural_form,
                "past_form": item.past_form,
                "semester": item.semester,
                "unit_name": item.unit_name,
                "source_note": item.source_note,
                "rights_basis": item.rights_basis,
            }
            for item in items
        ]
    return {"items": payload, "total": len(payload)}
