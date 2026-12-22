import hashlib
import json
import re

from sqlalchemy.orm import Session

from app.models.models import (
    ChineseItem,
    EnglishExercise,
    EnglishItem,
    MathWordProblem,
    ReadingPassage,
    ReadingQuestion,
    V12Content,
    WritingTask,
)


def _clean(value) -> str:
    return "" if value is None else str(value).strip()


def _text(value, limit: int | None = None):
    text = _clean(value)
    if not text:
        return None
    return text[:limit] if limit else text


def _int_or_none(value):
    if value in (None, ""):
        return None
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return None


def _jsonish(value):
    if value is None:
        return None
    if isinstance(value, (list, dict)):
        return value
    text = _clean(value)
    if not text:
        return None
    try:
        return json.loads(text)
    except (TypeError, json.JSONDecodeError):
        return text


def _words_list(value):
    if value is None:
        return None
    if isinstance(value, list):
        words = [str(item).strip() for item in value if str(item).strip()]
        return words or None
    text = _clean(value)
    if not text:
        return None
    parsed = None
    if text.startswith("["):
        try:
            parsed = json.loads(text)
        except (TypeError, json.JSONDecodeError):
            parsed = None
    if isinstance(parsed, list):
        words = [str(item).strip() for item in parsed if str(item).strip()]
    else:
        words = [part.strip() for part in re.split(r"[,，、;；/\s]+", text) if part.strip()]
    return words or None


def _category_code(value):
    text = _clean(value)
    return {
        "一类字": "category_1",
        "二类字": "category_2",
        "一类": "category_1",
        "二类": "category_2",
        "category_1": "category_1",
        "category_2": "category_2",
    }.get(text, text or None)


def _join_parts(parts, sep: str = "\n"):
    cleaned = []
    for part in parts:
        value = _clean(part)
        if value:
            cleaned.append(value)
    return sep.join(cleaned) or None


def _stable_hash(*parts) -> str:
    raw = json.dumps(parts, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _upsert_linked(
    db: Session,
    model,
    table_name: str,
    content: V12Content,
    values: dict,
    *,
    fallback_lookup: dict | None = None,
):
    row = None
    if content.legacy_table == table_name and content.legacy_id:
        row = db.query(model).filter_by(id=content.legacy_id).first()
    if row is None and fallback_lookup:
        row = db.query(model).filter_by(**fallback_lookup).first()
    supports_hash = hasattr(model, "content_hash")
    content_hash = _stable_hash(table_name, values) if supports_hash else None
    if row is None and supports_hash:
        row = db.query(model).filter_by(content_hash=content_hash).first()
    if row is None:
        row = model(**values)
        if supports_hash:
            row.content_hash = content_hash
        db.add(row)
        db.flush()
    else:
        for key, value in values.items():
            setattr(row, key, value)
        if supports_hash:
            row.content_hash = content_hash
        db.flush()
    content.legacy_table = table_name
    content.legacy_id = row.id
    return row


def _upsert_derived(db: Session, model, values: dict, dedupe_key: str):
    row = db.query(model).filter_by(content_hash=dedupe_key).first()
    if row is None:
        row = model(**values, content_hash=dedupe_key)
        db.add(row)
    else:
        for key, value in values.items():
            setattr(row, key, value)
        row.content_hash = dedupe_key
    db.flush()
    return row


def _legacy_math_difficulty(value) -> str:
    text = _clean(value).lower()
    if text in {"基础", "简单", "容易", "basic", "easy"}:
        return "basic"
    if text in {"进阶", "中等", "提高", "intermediate", "medium", "normal"}:
        return "intermediate"
    if text in {"挑战", "困难", "拔高", "advanced", "hard"}:
        return "advanced"
    return "basic"


def _source_fields(source, content: V12Content) -> dict:
    return {
        "source_file_id": source.id,
        "source_note": content.source_note or source.source_description,
        "rights_basis": content.rights_basis or source.rights_basis,
        "status": "published",
    }


def _sync_math(db: Session, source, entry: dict) -> None:
    sheet = entry["sheet"]
    payload = entry["payload"]
    content = entry["content"]
    if sheet not in {"数学_应用题", "数学_思维综合题"}:
        return
    grade_id = content.grade_id
    knowledge_tags = _text(payload.get("knowledge_points") or payload.get("knowledge_tags"))
    tags = [
        part.strip()
        for part in re.split(r"[,，、;；|/\n]+", knowledge_tags or "")
        if part.strip()
    ]
    values = {
        "grade_id": grade_id,
        "semester": _text(payload.get("semester"), 20),
        "textbook_version_id": None,
        "unit_name": _text(payload.get("unit_name"), 120),
        "knowledge_point": _text(knowledge_tags, 120),
        "knowledge_tags": tags,
        "sort_order": entry.get("row_no") or 0,
        "options_json": _jsonish(payload.get("options_json") or payload.get("options")),
        "question_type": _text(payload.get("question_type"), 60)
        or ("应用题" if sheet == "数学_应用题" else "思维综合题"),
        "difficulty": _legacy_math_difficulty(payload.get("difficulty")),
        "stem": _text(payload.get("question_text") or payload.get("stem")) or "",
        "answer": _text(payload.get("answer_text") or payload.get("answer")),
        "explanation": _text(payload.get("explanation")),
        **_source_fields(source, content),
    }
    _upsert_linked(db, MathWordProblem, "math_word_problems", content, values)


def _sync_chinese_reading_passage(db: Session, source, entry: dict) -> None:
    payload = entry["payload"]
    content = entry["content"]
    passage_code = _text(payload.get("passage_code")) or content.content_code
    values = {
        "passage_code": passage_code,
        "grade_id": content.grade_id,
        "subject_code": "chinese",
        "title": _text(payload.get("title"), 255) or passage_code,
        "body": _text(payload.get("body")) or "",
        "genre": _text(payload.get("genre"), 40),
        "difficulty": _text(payload.get("difficulty"), 20),
        "semester": _text(payload.get("semester"), 20),
        "unit_name": _text(payload.get("unit_name") or payload.get("unit"), 120),
        **_source_fields(source, content),
    }
    _upsert_linked(
        db,
        ReadingPassage,
        "reading_passages",
        content,
        values,
        fallback_lookup={"passage_code": passage_code},
    )


def _sync_writing_task(db: Session, source, entry: dict, *, english: bool = False) -> None:
    payload = entry["payload"]
    content = entry["content"]
    genre = _text(payload.get("writing_type") or payload.get("genre"), 40) or ("英语写作" if english else "作文")
    title_or_prompt = (
        _text(payload.get("topic"), 255)
        or _text(payload.get("title_or_prompt"), 255)
        or genre
    )
    outline_parts = [
        f"参考词语：{payload['reference_words']}" if _clean(payload.get("reference_words")) else "",
        f"参考句型：{payload['reference_patterns']}" if _clean(payload.get("reference_patterns")) else "",
        f"参考句型：{payload['reference_sentences']}" if _clean(payload.get("reference_sentences")) else "",
        f"范文：{payload['sample_text']}" if _clean(payload.get("sample_text")) else "",
        f"范文译文：{payload['sample_translation_cn']}" if _clean(payload.get("sample_translation_cn")) else "",
    ]
    values = {
        "grade_id": content.grade_id,
        "subject_code": "english" if english else "chinese",
        "genre": genre,
        "title_or_prompt": title_or_prompt,
        "requirements": _text(payload.get("requirements")),
        "suggested_length": _text(payload.get("suggested_length"), 40),
        "writing_lines": _int_or_none(payload.get("writing_lines")),
        "outline_tips": _join_parts(outline_parts),
        "rubric": _text(payload.get("rubric")),
        "picture_prompt": _text(payload.get("picture_prompt")),
        "semester": _text(payload.get("semester"), 20),
        "unit_name": _text(payload.get("unit_name") or payload.get("unit"), 120),
        **_source_fields(source, content),
    }
    _upsert_linked(db, WritingTask, "writing_tasks", content, values)


def _sync_chinese_word(db: Session, source, entry: dict, *, item_type: str = "word") -> ChineseItem:
    payload = entry["payload"]
    content = entry["content"]
    term = _text(payload.get("word") or payload.get("idiom"))
    annotation = _join_parts(
        [
            payload.get("meaning"),
            f"典故：{payload['origin_story']}" if _clean(payload.get("origin_story")) else "",
            f"例：{payload['example_sentence']}" if _clean(payload.get("example_sentence")) else "",
        ],
        sep="；",
    )
    values = {
        "item_type": item_type,
        "grade_id": content.grade_id,
        "semester": _text(payload.get("semester"), 20),
        "textbook_version_id": None,
        "unit_name": _text(payload.get("unit_name"), 120),
        "lesson_name": _text(payload.get("lesson_name"), 160),
        "title": _text(term, 255),
        "content": term or "",
        "pinyin": _text(payload.get("pinyin")),
        "annotation": annotation,
        "sort_order": entry.get("row_no") or 0,
        "dictation_prompt": _text(payload.get("dictation_prompt")),
        "memorize_scope": _text(payload.get("default_dictation_modes")),
        "prompt_mode": _text(payload.get("default_dictation_modes"), 30),
        **_source_fields(source, content),
    }
    row = _upsert_linked(db, ChineseItem, "chinese_items", content, values)
    if _clean(payload.get("default_dictation_modes")):
        dictation_values = {**values, "item_type": "dictation"}
        _upsert_derived(
            db,
            ChineseItem,
            dictation_values,
            _stable_hash("chinese_dictation", content.content_code),
        )
    return row


def _sync_chinese_direct(db: Session, source, entry: dict, char_items_by_code: dict) -> None:
    sheet = entry["sheet"]
    payload = entry["payload"]
    content = entry["content"]
    common = {
        "grade_id": content.grade_id,
        "semester": _text(payload.get("semester"), 20),
        "textbook_version_id": None,
        "unit_name": _text(payload.get("unit_name") or payload.get("unit"), 120),
        "lesson_name": None,
        "sort_order": entry.get("row_no") or 0,
        "dictation_prompt": None,
        "memorize_scope": None,
        "prompt_mode": None,
        **_source_fields(source, content),
    }
    if sheet == "语文_生字":
        character = _text(payload.get("character"))
        profile = _join_parts(
            [
                f"部首：{payload['radical']}" if _clean(payload.get("radical")) else "",
                f"笔画：{payload['stroke_count']}" if _clean(payload.get("stroke_count")) else "",
                f"结构：{payload['structure']}" if _clean(payload.get("structure")) else "",
            ],
            sep="；",
        )
        values = {
            **common,
            "item_type": "character",
            "title": _text(character, 255),
            "content": character or "",
            "pinyin": None,
            "annotation": profile,
            "character_category": _category_code(payload.get("character_category") or payload.get("category")),
            "radical": _text(payload.get("radical"), 40),
            "stroke_count": _int_or_none(payload.get("stroke_count")),
            "structure": _text(payload.get("structure"), 40),
            "stroke_order": _text(payload.get("stroke_order")),
            "words_json": _words_list(payload.get("words_json") or payload.get("example_words") or payload.get("words")),
        }
        row = _upsert_linked(db, ChineseItem, "chinese_items", content, values)
        char_items_by_code[content.content_code] = row
        return
    if sheet in {"语文_词语", "语文_成语"}:
        _sync_chinese_word(db, source, entry, item_type="word")
        return
    if sheet == "语文_古诗":
        values = {
            **common,
            "item_type": "poem",
            "title": _text(payload.get("title"), 255),
            "content": _text(payload.get("body")) or "",
            "pinyin": None,
            "annotation": _join_parts(
                [
                    f"（{payload['dynasty']}）{payload['author']}"
                    if _clean(payload.get("dynasty")) or _clean(payload.get("author"))
                    else "",
                    f"注释：{payload['annotation']}" if _clean(payload.get("annotation")) else "",
                    f"译文：{payload['translation']}" if _clean(payload.get("translation")) else "",
                ]
            ),
        }
        _upsert_linked(db, ChineseItem, "chinese_items", content, values)
        return
    if sheet == "语文_课文重点":
        values = {
            **common,
            "item_type": "article",
            "title": _text(payload.get("lesson_title"), 255),
            "content": _text(payload.get("key_points")) or "",
            "pinyin": None,
            "annotation": _join_parts(
                [
                    f"重点词语：{payload['key_words']}" if _clean(payload.get("key_words")) else "",
                    f"学习目标：{payload['learning_objectives']}" if _clean(payload.get("learning_objectives")) else "",
                ]
            ),
        }
        _upsert_linked(db, ChineseItem, "chinese_items", content, values)
        return
    if sheet == "语文_语言运用题":
        question_type = _text(payload.get("question_type"), 60) or "语言运用"
        values = {
            **common,
            "item_type": "article",
            "title": question_type,
            "lesson_name": _text(payload.get("knowledge_point"), 160),
            "content": _text(payload.get("question_text")) or "",
            "pinyin": None,
            "annotation": _join_parts(
                [
                    f"答案：{payload['answer']}" if _clean(payload.get("answer")) else "",
                    f"解析：{payload['explanation']}" if _clean(payload.get("explanation")) else "",
                ]
            ),
        }
        _upsert_linked(db, ChineseItem, "chinese_items", content, values)
        return
    if sheet == "语文_作文任务":
        _sync_writing_task(db, source, entry)
        return
    if sheet == "语文_阅读文章":
        _sync_chinese_reading_passage(db, source, entry)


def _sync_english_direct(db: Session, source, entry: dict) -> None:
    sheet = entry["sheet"]
    payload = entry["payload"]
    content = entry["content"]
    if sheet in {"英语_单词", "英语_短语", "英语_句型"}:
        if sheet == "英语_单词":
            item_type = "word"
            english_text = _text(payload.get("word"))
            chinese_meaning = _text(payload.get("meaning_cn"))
            phonetic = _text(payload.get("phonetic"), 255)
            part_of_speech = _text(payload.get("part_of_speech"), 80)
        elif sheet == "英语_短语":
            item_type = "phrase"
            english_text = _text(payload.get("phrase"))
            chinese_meaning = _text(payload.get("meaning_cn"))
            phonetic = None
            part_of_speech = None
        else:
            item_type = "sentence"
            english_text = (
                _text(payload.get("pattern_template"))
                or _text(payload.get("example_sentence"))
                or _text(payload.get("pattern_name"))
            )
            chinese_meaning = _text(payload.get("meaning_cn"))
            phonetic = None
            part_of_speech = None
        values = {
            "item_type": item_type,
            "grade_id": content.grade_id,
            "semester": _text(payload.get("semester"), 20),
            "textbook_version_id": None,
            "unit_name": _text(payload.get("unit_name"), 120),
            "english_text": english_text or "",
            "chinese_meaning": chinese_meaning,
            "phonetic": phonetic,
            "part_of_speech": part_of_speech,
            "example_sentence": _text(payload.get("example_sentence")),
            "plural_form": _text(payload.get("plural_form"), 120),
            "past_form": _text(payload.get("past_form"), 120),
            **_source_fields(source, content),
        }
        _upsert_linked(db, EnglishItem, "english_items", content, values)
        return
    if sheet == "英语_语法":
        values = {
            "grade_id": content.grade_id,
            "semester": _text(payload.get("semester"), 20),
            "unit_name": _text(payload.get("unit_name") or payload.get("unit"), 120),
            "exercise_type": _text(payload.get("question_type"), 40) or "语法",
            "prompt": _text(payload.get("question_text")) or _text(payload.get("grammar_point")) or "",
            "answer": _text(payload.get("acceptable_answers"))
            or _text(payload.get("answer_rule"))
            or _text(payload.get("answer")),
            "explanation": _text(payload.get("explanation")),
            "difficulty": _text(payload.get("difficulty"), 20) or "基础",
            **_source_fields(source, content),
        }
        _upsert_linked(db, EnglishExercise, "english_exercises", content, values)
        return
    if sheet == "英语_阅读文章":
        passage_code = _text(payload.get("passage_code")) or content.content_code
        values = {
            "passage_code": passage_code,
            "grade_id": content.grade_id,
            "subject_code": "english",
            "title": _text(payload.get("title"), 255) or passage_code,
            "body": _text(payload.get("body_en") or payload.get("body")) or "",
            "genre": _text(payload.get("topic"), 40) or "英语阅读",
            "difficulty": _text(payload.get("difficulty"), 20),
            "semester": _text(payload.get("semester"), 20),
            "unit_name": _text(payload.get("unit_name") or payload.get("unit"), 120),
            **_source_fields(source, content),
        }
        _upsert_linked(
            db,
            ReadingPassage,
            "reading_passages",
            content,
            values,
            fallback_lookup={"passage_code": passage_code},
        )
        return
    if sheet == "英语_写作任务":
        _sync_writing_task(db, source, entry, english=True)


def _sync_reading_question(db: Session, source, entry: dict) -> None:
    payload = entry["payload"]
    content = entry["content"]
    passage_code = _text(payload.get("passage_code"))
    if not passage_code:
        return
    passage = db.query(ReadingPassage).filter_by(passage_code=passage_code).first()
    if passage is None:
        return
    question_no = _int_or_none(payload.get("question_no") or payload.get("item_no"))
    if question_no is None:
        return
    options = payload.get("options")
    if options in (None, ""):
        options = payload.get("options_json")
    values = {
        "passage_id": passage.id,
        "question_no": question_no,
        "question_type": _text(payload.get("question_type"), 40) or "阅读题",
        "question_text": _text(payload.get("question_text")) or "",
        "options_json": _jsonish(options),
        "answer": _text(payload.get("answer"))
        or _text(payload.get("answer_text"))
        or _text(payload.get("acceptable_answers")),
        "explanation": _text(payload.get("explanation")),
        "points": _int_or_none(payload.get("score") if payload.get("score") not in (None, "") else payload.get("points")),
    }
    _upsert_linked(
        db,
        ReadingQuestion,
        "reading_questions",
        content,
        values,
        fallback_lookup={"passage_id": passage.id, "question_no": question_no},
    )


def _sync_chinese_senses(db: Session, entries: list[dict], char_items_by_code: dict) -> None:
    grouped: dict[str, list[dict]] = {}
    for entry in entries:
        character_code = _text(entry["payload"].get("character_code"))
        if character_code:
            grouped.setdefault(character_code, []).append(entry)

    for character_code, sense_entries in grouped.items():
        parent_item = char_items_by_code.get(character_code)
        if parent_item is None:
            parent_content = (
                db.query(V12Content)
                .filter_by(content_code=character_code)
                .first()
            )
            if (
                parent_content is not None
                and parent_content.legacy_table == "chinese_items"
                and parent_content.legacy_id
            ):
                parent_item = db.query(ChineseItem).filter_by(id=parent_content.legacy_id).first()
        if parent_item is None:
            continue

        ordered = sorted(
            sense_entries,
            key=lambda item: _int_or_none(item["payload"].get("sense_no")) or 0,
        )
        pinyins = []
        meanings = []
        for entry in ordered:
            payload = entry["payload"]
            pinyin = _text(payload.get("pinyin"))
            if pinyin and pinyin not in pinyins:
                pinyins.append(pinyin)
            meaning_parts = [
                _text(payload.get("meaning")),
                f"例：{payload['example_sentence']}" if _clean(payload.get("example_sentence")) else None,
            ]
            meaning = _join_parts(meaning_parts, sep="，")
            if meaning and meaning not in meanings:
                meanings.append(meaning)
            entry["content"].legacy_table = "chinese_items"
            entry["content"].legacy_id = parent_item.id

        if pinyins:
            parent_item.pinyin = " / ".join(pinyins)
        if meanings:
            parent_item.annotation = _join_parts(meanings, sep="；")
        words: list[str] = []
        existing_words = parent_item.words_json if isinstance(parent_item.words_json, list) else []
        for word in existing_words:
            if word and word not in words:
                words.append(word)
        for entry in ordered:
            for word in _words_list(entry["payload"].get("example_words")) or []:
                if word not in words:
                    words.append(word)
        if words:
            parent_item.words_json = words
        if hasattr(parent_item, "content_hash"):
            parent_item.content_hash = _stable_hash(
                "chinese_character",
                parent_item.content,
                parent_item.pinyin,
                parent_item.annotation,
            )
        db.flush()


def sync_v12_legacy_content(
    db: Session,
    subject_code: str,
    source,
    entries: list[dict],
) -> None:
    direct: list[dict] = []
    senses: list[dict] = []
    questions: list[dict] = []
    for entry in entries:
        sheet = entry["sheet"]
        if sheet == "语文_生字读音释义":
            senses.append(entry)
        elif sheet in {"语文_阅读问题", "英语_阅读问题"}:
            questions.append(entry)
        else:
            direct.append(entry)

    char_items_by_code: dict[str, ChineseItem] = {}
    for entry in direct:
        sheet = entry["sheet"]
        if subject_code == "math":
            _sync_math(db, source, entry)
        elif subject_code == "chinese":
            _sync_chinese_direct(db, source, entry, char_items_by_code)
        elif subject_code == "english":
            _sync_english_direct(db, source, entry)

    if subject_code == "chinese":
        _sync_chinese_senses(db, senses, char_items_by_code)
    for entry in questions:
        _sync_reading_question(db, source, entry)
