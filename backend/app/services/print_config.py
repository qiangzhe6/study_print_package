from typing import Literal


SubjectCode = Literal["math", "chinese", "english"]


V12_PRINT_TEMPLATES = {
    "math": ["math_arithmetic", "math_vertical", "math_word_problem", "math_comprehensive", "math_paper"],
    "chinese": ["chinese_character", "chinese_dictation", "chinese_poem", "chinese_reading", "chinese_writing", "chinese_paper"],
    "english": ["english_word", "english_four_line", "english_vocabulary", "english_sentence", "english_reading", "english_writing", "english_paper"],
}


def normalize_v12_print_config(payload: dict) -> dict:
    subject = str(payload.get("subject", "")).strip().lower()
    template = str(payload.get("template_code", "")).strip()
    if subject not in V12_PRINT_TEMPLATES:
        raise ValueError("打印学科必须为 math、chinese 或 english")
    if template not in V12_PRINT_TEMPLATES[subject]:
        raise ValueError("打印模板与学科不匹配")

    font_size = int(payload.get("font_size", 11))
    line_spacing = float(payload.get("line_spacing", 1.25))
    columns = int(payload.get("columns", 1))
    if not 8 <= font_size <= 18:
        raise ValueError("字体大小必须在 8 到 18 磅之间")
    if not 1.0 <= line_spacing <= 2.0:
        raise ValueError("行距倍数必须在 1.0 到 2.0之间")
    if columns not in (1, 2):
        raise ValueError("布局只能为单栏或双栏")

    return {
        "page_size": "A4",
        "color_mode": "black_white",
        "subject": subject,
        "template_code": template,
        "font_size": font_size,
        "line_spacing": line_spacing,
        "columns": columns,
        "include_answer_sheet": bool(payload.get("include_answer_sheet", True)),
        "include_chinese_hint": bool(payload.get("include_chinese_hint", True)),
        "calculation_area": bool(payload.get("calculation_area", False)),
        "writing_grid": str(payload.get("writing_grid", "plain")),
    }
