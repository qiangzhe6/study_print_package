import io

import openpyxl
import pytest

from app.parsers.v12_english_parsers import V12_ENGLISH_SHEETS, parse_v12_english_xlsx


def build_workbook(orphan_reading=False, orphan_paper=False):
    workbook = openpyxl.Workbook()
    for index, (sheet_name, headers) in enumerate(V12_ENGLISH_SHEETS.items()):
        sheet = workbook.active if index == 0 else workbook.create_sheet()
        sheet.title = sheet_name
        sheet.append(headers)
        sheet.append(["字段说明"] * len(headers))
        if sheet_name == "英语_阅读文章":
            sheet.append(["EP001", "Our School", "This is our school.", "这是我们的学校。", "school", "基础", "1,2,3", "授权来源", "", "可使用"])
        if sheet_name == "英语_阅读问题":
            sheet.append(["EQ001", "EP999" if orphan_reading else "EP001", 1, "选择题", "Is it school?", "这是学校吗？", '["Yes","No"]', "Yes", '["Yes"]', "Direct answer", 2])
        if sheet_name == "英语_试卷元数据":
            sheet.append(["EPAPER001", "英语阶段试卷", "1-6", "上学期", "阶段卷", 100, "", "", "可使用", True])
        if sheet_name == "英语_试卷题目":
            sheet.append(["EPAPER999" if orphan_paper else "EPAPER001", 1, "", "一、选择", "选择题", 5, "Choose the answer.", "A", "A", False])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_v12_english_parser_covers_all_sheets():
    parsed = parse_v12_english_xlsx(build_workbook())
    assert set(parsed) == set(V12_ENGLISH_SHEETS)
    assert parsed["英语_阅读文章"][0]["passage_code"] == "EP001"


def test_v12_english_parser_rejects_orphan_reading_question():
    with pytest.raises(ValueError, match="英语阅读问题关联文章不存在"):
        parse_v12_english_xlsx(build_workbook(orphan_reading=True))


def test_v12_english_parser_rejects_orphan_paper_item():
    with pytest.raises(ValueError, match="英语试卷题目关联试卷不存在"):
        parse_v12_english_xlsx(build_workbook(orphan_paper=True))
