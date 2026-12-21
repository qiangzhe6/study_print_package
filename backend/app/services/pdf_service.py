from io import BytesIO
from pathlib import Path
from uuid import uuid4

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from app.core.config import settings

FONT_NAME = "ChineseHei"


def _register_font() -> str:
    font_path = Path(settings.chinese_font_path)
    if not font_path.exists():
        raise FileNotFoundError("未找到简体中文字体，请通过 CHINESE_FONT_PATH 配置合法字体")
    try:
        pdfmetrics.registerFont(TTFont(FONT_NAME, str(font_path)))
    except Exception:
        return "Helvetica"
    return FONT_NAME


def render_math_pdf(
    questions,
    title: str = "小学口算练习",
    grade: str = "三年级",
    include_name_date: bool = True,
    include_answer_sheet: bool = True,
    margin_mm: float = 12,
    layout: str = "normal",
) -> bytes:
    """Render the A4 oral-calculation worksheet.

    ``layout="normal"``     3 columns of single-line equations.
    ``layout="vertical"``   2 columns with a reserved blank area under every
                            equation for column-form (竖式) working.

    The mini-program preview uses the same 3-column / 2-column A4 grid so the
    on-screen preview matches the exported PDF.
    """
    font_name = _register_font()
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    margin = margin_mm * 72 / 25.4
    vertical_layout = layout == "vertical"

    def header(page_title: str):
        c.setFillColorRGB(0, 0, 0)
        c.setFont(font_name, 16)
        c.drawCentredString(width / 2, height - margin - 10, page_title)
        c.setFont(font_name, 10)
        c.drawString(margin, height - margin - 28, f"年级：{grade}")
        if include_name_date:
            c.drawString(width / 2, height - margin - 28, "姓名：________")
            c.drawRightString(width - margin, height - margin - 28, "日期：________")

    def footer(page_number: int):
        c.setStrokeColorRGB(0.85, 0.85, 0.85)
        c.line(margin, 18, width - margin, 18)
        c.setFont(font_name, 9)
        c.setFillColorRGB(0.4, 0.4, 0.4)
        c.drawRightString(width - margin, 7, f"第 {page_number} 页")
        c.setFillColorRGB(0, 0, 0)

    page_number = 1
    header(title)
    available_top = height - margin - 52
    usable_height = available_top - 30
    columns = 2 if vertical_layout else 3
    min_row_height = 88 if vertical_layout else 34
    column_width = (width - 2 * margin) / columns
    rows_per_page = max(1, int(usable_height // min_row_height))
    page_capacity = rows_per_page * columns

    def draw_question(question, slot: int, row_step: float):
        row = slot // columns
        column = slot % columns
        x = margin + column * column_width
        top = available_top - row * row_step
        c.setFont(font_name, 12)
        operation = getattr(question, "operation", None)
        if operation is None:
            operation = question["operation"]
        left = getattr(question, "left", None) if hasattr(question, "left") else question["left"]
        right = getattr(question, "right", None) if hasattr(question, "right") else question["right"]
        remainder = getattr(question, "remainder", 0) if hasattr(question, "remainder") else question.get("remainder", 0)
        if operation == "add":
            expression = f"{left} + {right} = "
        elif operation == "subtract":
            expression = f"{left} - {right} = "
        elif operation == "multiply":
            expression = f"{left} × {right} = "
        elif remainder:
            expression = f"{left} ÷ {right} =     （余     ）"
        else:
            expression = f"{left} ÷ {right} = "
        number = getattr(question, "number", None) if hasattr(question, "number") else question["number"]
        text_y = top - 14
        c.setFillColorRGB(0, 0, 0)
        c.drawString(x, text_y, f"{number}.  {expression}")
        if vertical_layout:
            box_x = x + 20
            box_width = column_width - 30
            box_height = 58
            box_top = top - 24
            c.setStrokeColorRGB(0.78, 0.78, 0.78)
            c.setLineWidth(0.6)
            c.setDash(2.2, 2.2)
            c.rect(box_x, box_top - box_height, box_width, box_height, stroke=1, fill=0)
            c.setDash()
            c.setFont(font_name, 7.5)
            c.setFillColorRGB(0.62, 0.62, 0.62)
            c.drawString(box_x + 3, box_top - 10, "竖式 / 草稿")
            c.setFillColorRGB(0, 0, 0)

    total_questions = len(questions)
    for page_start in range(0, total_questions, page_capacity):
        if page_start > 0:
            footer(page_number)
            c.showPage()
            page_number += 1
            header(title)
        page_questions = questions[page_start:page_start + page_capacity]
        rows_used = max(1, int((len(page_questions) + columns - 1) // columns))
        # Spread rows evenly over the printable A4 height instead of clustering
        # all questions in the top-left corner (e.g. 20 questions in 3 columns).
        row_step = usable_height / rows_used
        for slot, question in enumerate(page_questions):
            draw_question(question, slot, row_step)

    footer(page_number)

    if include_answer_sheet:
        c.showPage()
        page_number += 1
        header(f"{title} - 答案")
        answer_top = height - margin - 52
        answer_row_height = 32
        answer_columns = 4
        answer_slot_capacity = int((answer_top - 30) // answer_row_height) * answer_columns

        for index, question in enumerate(questions):
            slot = index % answer_slot_capacity
            if index > 0 and slot == 0:
                footer(page_number)
                c.showPage()
                page_number += 1
                header(f"{title} - 答案")
            row = slot // answer_columns
            column = slot % answer_columns
            x = margin + column * (width - 2 * margin) / answer_columns
            y = answer_top - (row + 1) * answer_row_height
            c.setFont(font_name, 11)
            operation = getattr(question, "operation", None)
            if operation is None:
                operation = question["operation"]
            answer = getattr(question, "answer", None) if hasattr(question, "answer") else question["answer"]
            remainder = getattr(question, "remainder", 0) if hasattr(question, "remainder") else question.get("remainder", 0)
            answer_text = f"商 {answer}，余数 {remainder}" if operation == "divide" and remainder else str(answer)
            number = getattr(question, "number", None) if hasattr(question, "number") else question["number"]
            c.drawString(x, y, f"{number}. {answer_text}")
        footer(page_number)

    c.save()
    return buffer.getvalue()


def save_temporary_pdf(pdf_bytes: bytes) -> tuple[str, Path]:
    storage_dir = Path(settings.private_storage_dir) / "pdf"
    storage_dir.mkdir(parents=True, exist_ok=True)
    job_id = uuid4().hex
    path = storage_dir / f"{job_id}.pdf"
    path.write_bytes(pdf_bytes)
    return job_id, path
