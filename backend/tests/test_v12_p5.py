import pytest

from app.services.print_config import normalize_v12_print_config


def test_v12_print_config_normalizes_valid_a4_config():
    config = normalize_v12_print_config({
        "subject": "math",
        "template_code": "math_word_problem",
        "font_size": 12,
        "line_spacing": 1.4,
        "columns": 2,
        "include_answer_sheet": True,
        "calculation_area": True,
    })
    assert config["page_size"] == "A4"
    assert config["color_mode"] == "black_white"
    assert config["columns"] == 2
    assert config["include_answer_sheet"] is True


def test_v12_print_config_rejects_wrong_template_for_subject():
    with pytest.raises(ValueError, match="模板与学科不匹配"):
        normalize_v12_print_config({"subject": "math", "template_code": "chinese_writing"})


def test_v12_print_config_rejects_invalid_font_size():
    with pytest.raises(ValueError, match="字体大小"):
        normalize_v12_print_config({"subject": "english", "template_code": "english_word", "font_size": 30})
