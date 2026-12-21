import io

import openpyxl

from app.parsers.v12_common import data_rows_after_header


V12_MATH_SHEETS = {
    "数学_应用题": ["content_code", "subject", "grade_scope", "question_type", "knowledge_points", "difficulty", "question_text", "answer_text", "explanation", "score", "needs_calculation_area", "source_name", "source_url", "license_type"],
    "数学_思维综合题": ["content_code", "grade_scope", "question_type", "knowledge_points", "difficulty", "question_text", "answer_text", "explanation", "score", "needs_calculation_area", "source_name", "source_url", "license_type"],
    "数学_生成规则": ["rule_code", "grade_scope", "calculation_type", "operators", "number_min", "number_max", "digit_scope", "denominator_scope", "step_count", "difficulty", "allow_parentheses", "question_count_default", "answer_rule", "dedup_rule"],
    "数学_试卷元数据": ["paper_code", "paper_title", "grade_scope", "semester", "paper_type", "total_score", "duration_minutes", "source_file_name", "source_url", "license_type", "preserve_original_layout"],
    "数学_试卷题目": ["paper_code", "item_no", "content_code", "section_name", "question_type", "score", "question_text", "answer_text", "explanation", "extract_to_bank"],
}


def _parse_v12_sheet(workbook, sheet_name: str) -> list[dict]:
    if sheet_name not in workbook.sheetnames:
        raise ValueError(f"XLSX 缺少“{sheet_name}”Sheet")
    sheet = workbook[sheet_name]
    rows = sheet.iter_rows(values_only=True)
    headers = [str(value).strip() if value is not None else "" for value in next(rows, ())]
    data_rows, first_data_row = data_rows_after_header(rows)
    expected = V12_MATH_SHEETS[sheet_name]
    if headers != expected:
        raise ValueError(f"{sheet_name}模板表头不匹配，请使用V1.2标准模板")
    records = []
    for row_no, values in enumerate(data_rows, start=first_data_row):
        if all(value is None or (isinstance(value, str) and not value.strip()) for value in values):
            continue
        if len(values) != len(headers):
            raise ValueError(f"第 {row_no} 行列数与模板不一致")
        record = dict(zip(headers, values))
        record["row_no"] = row_no
        records.append(record)
    return records


def parse_v12_math_xlsx(content: bytes) -> dict[str, list[dict]]:
    workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    try:
        available = [name for name in V12_MATH_SHEETS if name in workbook.sheetnames]
        if not available:
            raise ValueError("XLSX 缺少可识别的V1.2数学工作表")
        return {name: _parse_v12_sheet(workbook, name) for name in available}
    finally:
        workbook.close()
