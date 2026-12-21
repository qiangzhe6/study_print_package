import io

import openpyxl

from app.parsers.v12_common import data_rows_after_header


V12_ENGLISH_SHEETS = {
    "英语_单词": ["content_code", "word", "phonetic", "part_of_speech", "meaning_cn", "plural_form", "past_form", "example_sentence", "image_asset_code", "applicable_grades", "practice_modes"],
    "英语_短语": ["content_code", "phrase", "meaning_cn", "example_sentence", "applicable_grades", "practice_modes"],
    "英语_句型": ["content_code", "pattern_name", "pattern_template", "example_sentence", "meaning_cn", "acceptable_answers", "applicable_grades"],
    "英语_语法": ["content_code", "grammar_point", "explanation", "example_sentence", "question_type", "question_text", "answer_rule", "acceptable_answers", "applicable_grades"],
    "英语_阅读文章": ["passage_code", "title", "body_en", "body_cn", "topic", "difficulty", "applicable_grades", "source_name", "source_url", "license_type"],
    "英语_阅读问题": ["question_code", "passage_code", "question_no", "question_type", "question_text", "question_hint_cn", "options", "answer", "acceptable_answers", "explanation", "score"],
    "英语_写作任务": ["content_code", "writing_type", "topic", "requirements", "reference_words", "reference_patterns", "sample_text", "sample_translation_cn", "rubric", "image_asset_code", "applicable_grades"],
    "英语_试卷元数据": ["paper_code", "paper_title", "grade_scope", "semester", "paper_type", "total_score", "source_file_name", "source_url", "license_type", "preserve_original_layout"],
    "英语_试卷题目": ["paper_code", "item_no", "content_code", "section_name", "question_type", "score", "question_text", "answer", "explanation", "extract_to_bank"],
}


def parse_v12_english_xlsx(content: bytes) -> dict[str, list[dict]]:
    workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        parsed: dict[str, list[dict]] = {}
        available_sheets = [name for name in V12_ENGLISH_SHEETS if name in workbook.sheetnames]
        if not available_sheets:
            raise ValueError("XLSX 缺少可识别的V1.2英语工作表")
        for sheet_name in available_sheets:
            expected_headers = V12_ENGLISH_SHEETS[sheet_name]
            sheet = workbook[sheet_name]
            rows = sheet.iter_rows(values_only=True)
            headers = [str(value).strip() if value is not None else "" for value in next(rows, ())]
            if headers != expected_headers:
                raise ValueError(f"{sheet_name}模板表头不匹配，请使用V1.2标准模板")
            data_rows, first_data_row = data_rows_after_header(rows)
            records = []
            for row_no, values in enumerate(data_rows, start=first_data_row):
                if all(value is None or (isinstance(value, str) and not value.strip()) for value in values):
                    continue
                if len(values) != len(headers):
                    raise ValueError(f"第 {row_no} 行列数与模板不一致")
                record = dict(zip(headers, values))
                record["row_no"] = row_no
                records.append(record)
            parsed[sheet_name] = records

        if "英语_阅读文章" in parsed and "英语_阅读问题" in parsed:
            passage_codes = {row["passage_code"] for row in parsed["英语_阅读文章"] if row.get("passage_code")}
            for question in parsed["英语_阅读问题"]:
                if question.get("passage_code") not in passage_codes:
                    raise ValueError(f"英语阅读问题关联文章不存在：{question.get('passage_code')}")

        if "英语_试卷元数据" in parsed and "英语_试卷题目" in parsed:
            paper_codes = {row["paper_code"] for row in parsed["英语_试卷元数据"] if row.get("paper_code")}
            for item in parsed["英语_试卷题目"]:
                if item.get("paper_code") not in paper_codes:
                    raise ValueError(f"英语试卷题目关联试卷不存在：{item.get('paper_code')}")

        return parsed
    finally:
        workbook.close()
