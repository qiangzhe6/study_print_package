from io import BytesIO
from pypdf import PdfReader

from app.services.math_engine import MathConfig, generate_math
from app.services.pdf_service import render_math_pdf


def test_math_pdf_is_a4_has_questions_and_answer_page():
    questions = generate_math(MathConfig(
        grade=3,
        operations=("add", "subtract", "multiply"),
        count=20,
        operand_digits=(1, 2),
        seed=2026,
    ))
    assert not hasattr(questions, "code")
    pdf_bytes = render_math_pdf(
        questions,
        title="三年级口算练习",
        grade="三年级",
        include_answer_sheet=True,
    )

    reader = PdfReader(BytesIO(pdf_bytes))
    assert len(reader.pages) >= 2
    page = reader.pages[0]
    width = float(page.mediabox.width)
    height = float(page.mediabox.height)
    assert abs(width - 595.275590551181) < 1
    assert abs(height - 841.8897637795276) < 1
    text = "\n".join(p.extract_text() or "" for p in reader.pages)
    assert "三年级口算练习" in text
    assert "答案" in text


def test_math_pdf_supports_normal_and_vertical_space_layouts():
    questions = generate_math(MathConfig(
        grade=3,
        operations=("add", "subtract"),
        count=12,
        operand_digits=(1, 2),
        seed=2026,
    ))
    normal = render_math_pdf(questions, title="三年级口算练习", grade="三年级", include_answer_sheet=False)
    vertical = render_math_pdf(questions, title="三年级口算练习", grade="三年级", include_answer_sheet=False, layout="vertical")
    normal_text = "\n".join(p.extract_text() or "" for p in PdfReader(BytesIO(normal)).pages)
    vertical_reader = PdfReader(BytesIO(vertical))
    vertical_text = "\n".join(p.extract_text() or "" for p in vertical_reader.pages)
    assert "竖式 / 草稿" not in normal_text
    assert "竖式 / 草稿" in vertical_text
    page = vertical_reader.pages[0]
    assert abs(float(page.mediabox.width) - 595.275590551181) < 1
    assert abs(float(page.mediabox.height) - 841.8897637795276) < 1


def test_math_word_pdf_defaults_to_question_plus_blank_answer_area():
    from app.services.math_word_pdf_service import render_math_word_pdf

    items = [{
        "id": 1,
        "stem": "小明有 5 支铅笔，又买了 3 支，现在一共有多少支铅笔？",
        "answer": "5+3=8（支）",
        "explanation": "求一共有多少，用加法计算。",
        "knowledge_tags": ["加法"],
        "source_note": "原创生成：不应出现在练习页",
        "question_type": "应用题",
    }]
    text = "\n".join(
        p.extract_text() or ""
        for p in PdfReader(BytesIO(render_math_word_pdf(items, "一年级", include_answer_sheet=False))).pages
    )
    assert "小明有 5 支铅笔" in text
    assert "答：" in text
    assert "来源" not in text
    assert "不应出现在练习页" not in text
