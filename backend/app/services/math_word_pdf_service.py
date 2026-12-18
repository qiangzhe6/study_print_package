from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from app.services.pdf_service import _register_font


_TEMPLATE_MODES = {"standard", "blank", "exam", "choice"}


def _wrap(text: str, font_name: str, font_size: int, max_width: float) -> list[str]:
    lines = []
    for paragraph in str(text or "").split("\n"):
        line = ""
        for char in paragraph:
            candidate = line + char
            if line and stringWidth(candidate, font_name, font_size) > max_width:
                lines.append(line)
                line = char
            else:
                line = candidate
        lines.append(line)
    return lines


def render_math_word_pdf(items: list[dict], grade: str, template_mode: str = "standard", include_answer_sheet: bool = True) -> bytes:
    if template_mode not in _TEMPLATE_MODES:
        template_mode = "standard"
    font_name = _register_font()
    buffer = BytesIO()
    width, height = A4
    margin = 42
    content_width = width - 2 * margin
    pdf = canvas.Canvas(buffer, pagesize=A4)
    page_number = 1

    def header(title: str):
        pdf.setFont(font_name, 16)
        pdf.drawCentredString(width / 2, height - margin, title)
        pdf.setFont(font_name, 10)
        pdf.drawString(margin, height - margin - 24, f"年级：{grade}")
        pdf.drawRightString(width - margin, height - margin - 24, "姓名：________    日期：________")

    def footer():
        pdf.setFont(font_name, 9)
        pdf.drawRightString(width - margin, 18, f"第 {page_number} 页")

    header("数学应用题练习")
    y = height - margin - 58

    for index, item in enumerate(items, start=1):
        stem_lines = _wrap(f"{index}. {item['stem']}", font_name, 11, content_width)
        question_height = len(stem_lines) * 18 + (100 if template_mode in {"standard", "blank"} else 58)
        if y - question_height < margin:
            footer()
            pdf.showPage()
            page_number += 1
            header("数学应用题练习")
            y = height - margin - 58

        pdf.setFont(font_name, 11)
        line_y = y
        for line in stem_lines:
            pdf.drawString(margin, line_y, line)
            line_y -= 18

        options = item.get("options_json")
        if template_mode == "choice" and isinstance(options, list):
            for option_index, option in enumerate(options):
                label = chr(65 + option_index)
                pdf.setFont(font_name, 10)
                pdf.drawString(margin + 14, line_y, f"{label}. {option}")
                line_y -= 18

        pdf.setFont(font_name, 9)
        pdf.setStrokeColorRGB(0.75, 0.75, 0.75)
        blank_count = 3 if template_mode == "blank" else 1
        for _ in range(blank_count):
            pdf.line(margin + 14, line_y - 6, width - margin, line_y - 6)
            line_y -= 30
        y = line_y - 10

    footer()

    if include_answer_sheet:
        pdf.showPage()
        page_number += 1
        header("数学应用题 · 答案解析")
        y = height - margin - 58
        for index, item in enumerate(items, start=1):
            lines = _wrap(f"{index}. 答案：{item.get('answer') or '（未提供）'}", font_name, 11, content_width)
            explanation = item.get("explanation")
            if explanation:
                lines.extend(_wrap(f"解析：{explanation}", font_name, 10, content_width))
            block_height = len(lines) * 18 + 12
            if y - block_height < margin:
                footer()
                pdf.showPage()
                page_number += 1
                header("数学应用题 · 答案解析")
                y = height - margin - 58
            pdf.setFont(font_name, 11)
            line_y = y
            for line_index, line in enumerate(lines):
                pdf.setFont(font_name, 10 if line.startswith("解析：") else 11)
                pdf.drawString(margin, line_y, line)
                line_y -= 18
            y = line_y - 12

    footer()
    pdf.save()
    return buffer.getvalue()
