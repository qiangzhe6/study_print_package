import json

import openpyxl


_TEMPLATE_HEADERS = {
    "数学应用题": [
        "sort_order", "grade", "semester", "unit", "knowledge_tags", "difficulty",
        "question_type", "stem", "answer", "explanation", "options_json", "source_note",
    ],
}


def parse_math_word_problem_xlsx(content: bytes) -> list[dict]:
    workbook = openpyxl.load_workbook(io_bytes(content), read_only=True, data_only=True)
    try:
        sheet_name = "数学应用题"
        if sheet_name not in workbook.sheetnames:
            raise ValueError("XLSX 缺少“数学应用题”Sheet")
        sheet = workbook[sheet_name]
        rows = sheet.iter_rows(values_only=True)
        headers = [str(value).strip() if value is not None else "" for value in next(rows, ())]
        if headers != _TEMPLATE_HEADERS[sheet_name]:
            raise ValueError("数学应用题模板表头不匹配，请使用 V1.1 标准模板")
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


def io_bytes(content: bytes):
    import io
    return io.BytesIO(content)


def validate_math_options_json(value):
    if value in (None, ""):
        return None
    if isinstance(value, (dict, list)):
        return value
    try:
        parsed = json.loads(str(value).strip())
    except json.JSONDecodeError:
        raise ValueError("options_json 必须是合法 JSON")
    if not isinstance(parsed, list):
        raise ValueError("options_json 必须为选项数组")
    return parsed
