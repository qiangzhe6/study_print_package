import io

import openpyxl


V12_CHINESE_SHEETS = {
    "语文_生字": ["content_code", "character", "radical", "stroke_count", "structure", "applicable_grades", "grade_min", "grade_max", "recommended_grade", "source_name", "license_type"],
    "语文_生字读音释义": ["character_code", "sense_no", "pinyin", "meaning", "example_words", "example_sentence", "is_polyphonic"],
    "语文_词语": ["content_code", "word", "pinyin", "meaning", "example_sentence", "applicable_grades", "default_dictation_modes"],
    "语文_成语": ["content_code", "idiom", "pinyin", "meaning", "origin_story", "example_sentence", "applicable_grades", "default_dictation_modes"],
    "语文_古诗": ["content_code", "title", "author", "dynasty", "body", "annotation", "translation", "applicable_grades"],
    "语文_课文重点": ["content_code", "lesson_title", "key_points", "key_words", "learning_objectives", "applicable_grades"],
    "语文_阅读文章": ["passage_code", "title", "body", "genre", "difficulty", "applicable_grades", "source_name", "source_url", "license_type"],
    "语文_阅读问题": ["question_code", "passage_code", "question_no", "question_type", "question_text", "options", "answer", "explanation", "score"],
    "语文_语言运用题": ["content_code", "question_type", "knowledge_point", "question_text", "answer", "explanation", "applicable_grades"],
    "语文_作文任务": ["content_code", "writing_type", "topic", "requirements", "reference_words", "reference_sentences", "sample_text", "rubric", "applicable_grades"],
}


def parse_v12_chinese_xlsx(content: bytes) -> dict[str, list[dict]]:
    workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        parsed: dict[str, list[dict]] = {}
        for sheet_name, expected_headers in V12_CHINESE_SHEETS.items():
            if sheet_name not in workbook.sheetnames:
                raise ValueError(f"XLSX 缺少“{sheet_name}”Sheet")
            sheet = workbook[sheet_name]
            rows = sheet.iter_rows(values_only=True)
            headers = [str(value).strip() if value is not None else "" for value in next(rows, ())]
            if headers != expected_headers:
                raise ValueError(f"{sheet_name}模板表头不匹配，请使用V1.2标准模板")
            records = []
            for row_no, values in enumerate(rows, start=3):
                if all(value is None or (isinstance(value, str) and not value.strip()) for value in values):
                    continue
                if len(values) != len(headers):
                    raise ValueError(f"第 {row_no} 行列数与模板不一致")
                record = dict(zip(headers, values))
                record["row_no"] = row_no
                records.append(record)
            parsed[sheet_name] = records

        passage_codes = {row["passage_code"] for row in parsed["语文_阅读文章"] if row.get("passage_code")}
        for question in parsed["语文_阅读问题"]:
            if question.get("passage_code") not in passage_codes:
                raise ValueError(f"阅读问题关联文章不存在：{question.get('passage_code')}")

        character_codes = {row["content_code"] for row in parsed["语文_生字"] if row.get("content_code")}
        for sense in parsed["语文_生字读音释义"]:
            if sense.get("character_code") not in character_codes:
                raise ValueError(f"生字读音释义关联生字不存在：{sense.get('character_code')}")

        return parsed
    finally:
        workbook.close()
