import io

import openpyxl

from app.parsers.v12_math_parsers import V12_MATH_SHEETS, parse_v12_math_xlsx


def test_v12_math_template_parses_all_five_sheets():
    workbook = openpyxl.Workbook()
    for index, (sheet_name, headers) in enumerate(V12_MATH_SHEETS.items()):
        sheet = workbook.create_sheet(title=sheet_name) if index else workbook.active
        if index == 0:
            sheet.title = sheet_name
        sheet.append(headers)
        sheet.append([f"V12-{index}-CODE"] + [""] * (len(headers) - 1))
    buffer = io.BytesIO()
    workbook.save(buffer)

    parsed = parse_v12_math_xlsx(buffer.getvalue())
    assert set(parsed) == set(V12_MATH_SHEETS)
    assert all(isinstance(rows, list) for rows in parsed.values())
    assert parsed["数学_应用题"]
    assert parsed["数学_应用题"][0]["content_code"] == "V12-0-CODE"
