from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from app.services.pdf_service import _register_font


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


def draw_english_exercise_body(doc, items: list[dict]) -> None:
    """Draw grammar/sentence exercises into an existing flowing document."""
    width, _height = A4
    margin = 42
    content_width = width - 2 * margin
    pdf = doc.pdf
    font_name = doc.font
    for index, item in enumerate(items, start=1):
        lines = _wrap(f"{index}. {item.get('prompt') or ''}", font_name, 11, content_width)
        doc.ensure_space(len(lines) * 18 + 42)
        for line in lines:
            pdf.setFont(font_name, 11)
            pdf.setFillColorRGB(0, 0, 0)
            pdf.drawString(margin, doc.y, line)
            doc.y -= 18
        pdf.setStrokeColorRGB(0.75, 0.75, 0.75)
        pdf.setLineWidth(0.6)
        pdf.line(margin + 14, doc.y - 8, width - margin, doc.y - 8)
        doc.y -= 38


def draw_english_exercise_answers(doc, items: list[dict]) -> None:
    """Draw grammar/sentence answers into an existing flowing document."""
    width, _height = A4
    margin = 42
    content_width = width - 2 * margin
    pdf = doc.pdf
    font_name = doc.font
    for index, item in enumerate(items, start=1):
        lines = _wrap(f"{index}. {item.get('answer') or ''}", font_name, 11, content_width)
        if item.get("explanation"):
            lines.extend(_wrap(f"解析：{item['explanation']}", font_name, 10, content_width))
        doc.ensure_space(len(lines) * 18 + 18)
        for line in lines:
            pdf.setFont(font_name, 10 if line.startswith("解析：") else 11)
            pdf.setFillColorRGB(0, 0, 0)
            pdf.drawString(margin, doc.y, line)
            doc.y -= 18
        doc.y -= 12


def render_english_exercise_pdf(items: list[dict], grade: str, include_answer_sheet: bool = True) -> bytes:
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

    def footer():
        pdf.setFont(font_name, 9)
        pdf.drawRightString(width - margin, 18, f"第 {page_number} 页")

    header("英语练习")
    y = height - margin - 58
    for index, item in enumerate(items, start=1):
        lines = _wrap(f"{index}. {item['prompt']}", font_name, 11, content_width)
        if y - len(lines) * 18 - 42 < margin:
            footer()
            pdf.showPage()
            page_number += 1
            header("英语练习")
            y = height - margin - 58
        for line in lines:
            pdf.setFont(font_name, 11)
            pdf.drawString(margin, y, line)
            y -= 18
        pdf.setStrokeColorRGB(0.75, 0.75, 0.75)
        pdf.line(margin + 14, y - 8, width - margin, y - 8)
        y -= 38

    footer()
    if include_answer_sheet:
        pdf.showPage()
        page_number += 1
        header("英语练习 · 参考答案")
        y = height - margin - 58
        for index, item in enumerate(items, start=1):
            lines = _wrap(f"{index}. {item['answer']}", font_name, 11, content_width)
            if item.get("explanation"):
                lines.extend(_wrap(f"解析：{item['explanation']}", font_name, 10, content_width))
            for line in lines:
                if y < margin:
                    footer()
                    pdf.showPage()
                    page_number += 1
                    header("英语练习 · 参考答案")
                    y = height - margin - 58
                pdf.setFont(font_name, 10 if line.startswith("解析：") else 11)
                pdf.drawString(margin, y, line)
                y -= 18
            y -= 12
        footer()

    pdf.save()
    return buffer.getvalue()
