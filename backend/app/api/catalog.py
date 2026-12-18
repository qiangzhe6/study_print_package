from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import get_db
from app.models.models import ChineseItem, EnglishItem, Grade, MathWordProblem, WritingTask

router = APIRouter(prefix="/api/v1/mini", tags=["mini-catalog"])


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
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/catalog")
def mini_catalog(db: Session = Depends(get_db)):
    grades = db.query(Grade).order_by(Grade.grade_number).all()
    return {
        "grades": [{"grade": grade.grade_number, "label": grade.display_name} for grade in grades],
        "content_types": [
            {"subject": "math", "code": "word_problem", "label": "数学应用题"},
            {"subject": "chinese", "code": "character", "label": "语文生字"},
            {"subject": "chinese", "code": "word", "label": "语文词语"},
            {"subject": "chinese", "code": "poem", "label": "古诗课文"},
            {"subject": "chinese", "code": "reading", "label": "阅读理解"},
            {"subject": "chinese", "code": "writing", "label": "作文任务"},
            {"subject": "english", "code": "word", "label": "英语单词"},
            {"subject": "english", "code": "phrase", "label": "英语短语"},
            {"subject": "english", "code": "sentence", "label": "英语句子"},
            {"subject": "english", "code": "exercise", "label": "英语练习"},
        ],
    }


@router.get("/content")
def mini_content(
    subject: str = Query(pattern="^(math|chinese|english)$"),
    grade: int = Query(ge=1, le=6),
    content_type: str | None = None,
    limit: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
):
    grade_row = db.query(Grade).filter_by(grade_number=grade).first()
    if grade_row is None:
        return {"items": [], "total": 0}

    if subject == "math":
        query = db.query(MathWordProblem).filter_by(status="published", grade_id=grade_row.id)
        if content_type:
            query = query.filter_by(question_type=content_type)
        items = query.order_by(MathWordProblem.sort_order, MathWordProblem.id).limit(limit).all()
        return {
            "items": [
                {
                    "id": item.id,
                    "subject": "math",
                    "content_type": "word_problem",
                    "title": item.stem[:40],
                    "stem": item.stem,
                    "answer": item.answer,
                    "explanation": item.explanation,
                    "difficulty": item.difficulty,
                    "options_json": item.options_json,
                    "knowledge_tags": item.knowledge_tags,
                }
                for item in items
            ],
            "total": len(items),
        }

    if subject == "chinese" and content_type == "writing":
        writing_items = db.query(WritingTask).filter_by(status="published", grade_id=grade_row.id).limit(limit).all()
        return {
            "items": [{"id": item.id, "genre": item.genre, "title_or_prompt": item.title_or_prompt, "requirements": item.requirements, "writing_lines": item.writing_lines} for item in writing_items],
            "total": len(writing_items),
        }

    model = ChineseItem if subject == "chinese" else EnglishItem
    query = db.query(model).filter_by(status="published", grade_id=grade_row.id)
    if content_type:
        query = query.filter_by(item_type=content_type)
    items = query.limit(limit).all()
    if subject == "chinese":
        payload = [{"id": item.id, "subject": "chinese", "content_type": item.item_type, "title": item.title or item.lesson_name, "content": item.content, "pinyin": item.pinyin, "annotation": item.annotation} for item in items]
    else:
        payload = [{"id": item.id, "subject": "english", "content_type": item.item_type, "english_text": item.english_text, "chinese_meaning": item.chinese_meaning, "phonetic": item.phonetic, "part_of_speech": item.part_of_speech} for item in items]
    return {"items": payload, "total": len(payload)}
