import io

import openpyxl


_CHINESE_VOCAB_HEADERS = [
    "sort_order", "grade", "semester", "unit", "lesson", "item_type", "term",
    "pinyin", "meaning", "example", "dictation_prompt", "source_note",
]
_CHINESE_TEXT_HEADERS = [
    "sort_order", "grade", "semester", "unit", "content_title", "content_type",
    "author", "dynasty", "body", "memorize_scope", "prompt_mode", "source_note",
]


def _parse_sheet(content: bytes, sheet_name: str, headers: list[str]) -> list[dict]:
    workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        if sheet_name not in workbook.sheetnames:
            raise ValueError(f"XLSX 缺少“{sheet_name}”Sheet")
        sheet = workbook[sheet_name]
        rows = sheet.iter_rows(values_only=True)
        actual = [str(value).strip() if value is not None else "" for value in next(rows, ())]
        if actual != headers:
            raise ValueError(f"{sheet_name}模板表头不匹配，请使用 V1.1 标准模板")
        records = []
        for row_no, values in enumerate(rows, start=2):
            if all(value is None or (isinstance(value, str) and not value.strip()) for value in values):
                continue
            if len(values) != len(headers):
                raise ValueError(f"第 {row_no} 行列数与模板不一致")
            record = dict(zip(headers, values))
            record["row_no"] = row_no
            records.append(record)
        return records
    finally:
        workbook.close()


def parse_chinese_vocab_xlsx(content: bytes) -> list[dict]:
    return _parse_sheet(content, "语文词条", _CHINESE_VOCAB_HEADERS)


def parse_chinese_text_xlsx(content: bytes) -> list[dict]:
    return _parse_sheet(content, "古诗课文", _CHINESE_TEXT_HEADERS)


_READING_PASSAGE_HEADERS = [
    "passage_code", "grade", "title", "body", "genre", "difficulty", "source_note",
]
_READING_QUESTION_HEADERS = [
    "passage_code", "question_no", "question_type", "question_text",
    "options_json", "answer", "explanation", "points",
]
_ENGLISH_EXERCISE_HEADERS = [
    "sort_order", "grade", "unit", "exercise_type", "prompt", "answer",
    "explanation", "difficulty", "source_note",
]
_WRITING_HEADERS = [
    "sort_order", "grade", "genre", "title_or_prompt", "requirements",
    "suggested_length", "writing_lines", "outline_tips", "rubric", "source_note",
]


def parse_reading_passage_xlsx(content: bytes) -> list[dict]:
    return _parse_sheet(content, "阅读文章", _READING_PASSAGE_HEADERS)


def parse_reading_question_xlsx(content: bytes) -> list[dict]:
    return _parse_sheet(content, "阅读题目", _READING_QUESTION_HEADERS)


def parse_writing_task_xlsx(content: bytes) -> list[dict]:
    return _parse_sheet(content, "作文任务", _WRITING_HEADERS)


def parse_english_exercise_xlsx(content: bytes) -> list[dict]:
    return _parse_sheet(content, "英语练习", _ENGLISH_EXERCISE_HEADERS)
