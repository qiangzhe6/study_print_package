import io

import openpyxl

from app.api.admin import _normalize_v12_record
from app.parsers.v12_math_parsers import V12_MATH_SHEETS, parse_v12_math_xlsx
from app.services.import_service import _flatten_v12_records


def test_v12_math_template_parses_all_five_sheets():
    workbook = openpyxl.Workbook()
    for index, (sheet_name, headers) in enumerate(V12_MATH_SHEETS.items()):
        sheet = workbook.create_sheet(title=sheet_name) if index else workbook.active
        if index == 0:
            sheet.title = sheet_name
        sheet.append(headers)
        sheet.append(["字段说明"] * len(headers))
        sheet.append([f"V12-{index}-CODE"] + [""] * (len(headers) - 1))
    buffer = io.BytesIO()
    workbook.save(buffer)

    parsed = parse_v12_math_xlsx(buffer.getvalue())
    assert set(parsed) == set(V12_MATH_SHEETS)
    assert all(isinstance(rows, list) for rows in parsed.values())
    assert parsed["数学_应用题"]
    assert parsed["数学_应用题"][0]["content_code"] == "V12-0-CODE"
    flattened = _flatten_v12_records(parsed)
    assert len({record["row_no"] for record in flattened}) == len(flattened)
    valid_math_row = {
        "_v12_sheet": "数学_应用题",
        "content_code": "MATH-001",
        "grade_scope": "1年级",
        "question_type": "应用题",
        "question_text": "小明有3个苹果，又买2个，一共有多少个？",
        "answer_text": "5个",
    }
    normalized, errors = _normalize_v12_record("math", valid_math_row, 1, "V2资料包", "原创授权")
    assert errors == []
    assert normalized["question_text"].startswith("小明")


def test_v12_math_parser_preserves_first_data_row_without_description_row():
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "数学_试卷元数据"
    headers = V12_MATH_SHEETS["数学_试卷元数据"]
    sheet.append(headers)
    sheet.append(["MATH-PAPER-01", "一年级测试卷", "1年级", "上学期", "练习卷", 100, 60, "", "", "原创", True])
    buffer = io.BytesIO()
    workbook.save(buffer)

    parsed = parse_v12_math_xlsx(buffer.getvalue())
    assert len(parsed["数学_试卷元数据"]) == 1
    assert parsed["数学_试卷元数据"][0]["paper_code"] == "MATH-PAPER-01"
