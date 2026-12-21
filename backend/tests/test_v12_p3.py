import io

import openpyxl
import pytest

from app.parsers.v12_chinese_parsers import V12_CHINESE_SHEETS, parse_v12_chinese_xlsx


def build_workbook(extra_reading_question=False, extra_sense=False):
    workbook = openpyxl.Workbook()
    for index, (sheet_name, headers) in enumerate(V12_CHINESE_SHEETS.items()):
        sheet = workbook.active if index == 0 else workbook.create_sheet()
        sheet.title = sheet_name
        sheet.append(headers)
        sheet.append(["字段说明"] * len(headers))
        if sheet_name == "语文_生字":
            sheet.append(["CH001", "好", "女", 6, "左右", "1,2,3", 1, 6, 1, "授权来源", "可使用"])
        if sheet_name == "语文_生字读音释义":
            sheet.append(["CH001" if not extra_sense else "CH999", 1, "hao", "美好", "美好", "今天真好", "否"])
        if sheet_name == "语文_阅读文章":
            sheet.append(["RP001", "春天", "春天来了", "记叙文", "基础", "1,2,3", "授权来源", "", "可使用"])
        if sheet_name == "语文_阅读问题":
            sheet.append(["RQ001", "RP001" if not extra_reading_question else "RP999", 1, "选择题", "春天来了吗？", '["是","否"]', "是", "文章开头提到春天", 2])
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_v12_chinese_parser_covers_all_sheets():
    parsed = parse_v12_chinese_xlsx(build_workbook())
    assert set(parsed) == set(V12_CHINESE_SHEETS)
    assert parsed["语文_阅读文章"][0]["passage_code"] == "RP001"


def test_v12_chinese_parser_rejects_orphan_reading_question():
    with pytest.raises(ValueError, match="阅读问题关联文章不存在"):
        parse_v12_chinese_xlsx(build_workbook(extra_reading_question=True))


def test_v12_chinese_parser_rejects_orphan_character_sense():
    with pytest.raises(ValueError, match="生字读音释义关联生字不存在"):
        parse_v12_chinese_xlsx(build_workbook(extra_sense=True))
