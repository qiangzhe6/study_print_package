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
