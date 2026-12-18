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


def render_reading_pdf(passage: dict, questions: list[dict], grade: str, include_answer_sheet: bool = True) -> bytes:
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

    header("阅读理解练习")
    y = height - margin - 58
    title_lines = _wrap(passage["title"], font_name, 13, content_width)
    for line in title_lines:
        pdf.setFont(font_name, 13)
        pdf.drawCentredString(width / 2, y, line)
        y -= 22

    for line in _wrap(passage["body"], font_name, 11, content_width):
        if y < margin + 30:
            pdf.setFont(font_name, 9)
            pdf.drawRightString(width - margin, 18, f"第 {page_number} 页")
            pdf.showPage()
            page_number += 1
            header("阅读理解练习")
            y = height - margin - 58
        pdf.setFont(font_name, 11)
        pdf.drawString(margin, y, line)
        y -= 16

    y -= 14
    for index, question in enumerate(questions, start=1):
        lines = _wrap(f"{index}. {question['question_text']}", font_name, 11, content_width)
        block_height = len(lines) * 18 + 45
        if y - block_height < margin:
            pdf.showPage()
            page_number += 1
            header("阅读理解练习")
            y = height - margin - 58
        for line in lines:
            pdf.setFont(font_name, 11)
            pdf.drawString(margin, y, line)
            y -= 18
        pdf.setStrokeColorRGB(0.75, 0.75, 0.75)
        pdf.line(margin + 14, y - 8, width - margin, y - 8)
        y -= 36

    if include_answer_sheet:
        pdf.showPage()
        page_number += 1
        header("阅读理解 · 答案解析")
        y = height - margin - 58
        for index, question in enumerate(questions, start=1):
            lines = _wrap(f"{index}. 答案：{question.get('answer') or '（未提供）'}", font_name, 11, content_width)
            if question.get("explanation"):
                lines.extend(_wrap(f"解析：{question['explanation']}", font_name, 10, content_width))
            for line in lines:
                if y < margin:
                    pdf.showPage()
                    page_number += 1
                    header("阅读理解 · 答案解析")
                    y = height - margin - 58
                pdf.setFont(font_name, 10)
                pdf.drawString(margin, y, line)
                y -= 18
            y -= 12

    pdf.setFont(font_name, 9)
    pdf.drawRightString(width - margin, 18, f"第 {page_number} 页")
    pdf.save()
    return buffer.getvalue()


def render_writing_pdf(task: dict, grade: str) -> bytes:
    font_name = _register_font()
    buffer = BytesIO()
    width, height = A4
    margin = 42
    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.setFont(font_name, 16)
    pdf.drawCentredString(width / 2, height - margin, "作文练习稿纸")
    pdf.setFont(font_name, 10)
    pdf.drawString(margin, height - margin - 24, f"年级：{grade}")
    pdf.drawRightString(width - margin, height - margin - 24, "姓名：________    日期：________")

    y = height - margin - 58
    for line in _wrap(str(task["title_or_prompt"]), font_name, 12, width - 2 * margin):
        pdf.setFont(font_name, 12)
        pdf.drawString(margin, y, line)
        y -= 20
    if task.get("requirements"):
        for line in _wrap(f"要求：{task['requirements']}", font_name, 10, width - 2 * margin):
            pdf.setFont(font_name, 10)
            pdf.drawString(margin, y, line)
            y -= 16

    line_count = int(task.get("writing_lines") or 22)
    line_count = max(10, min(line_count, 45))
    spacing = max(18, min(24, (y - margin - 20) / line_count))
    pdf.setStrokeColorRGB(0.78, 0.81, 0.85)
    for _ in range(line_count):
        if y - spacing < margin:
            break
        y -= spacing
        pdf.line(margin, y, width - margin, y)

    pdf.setFont(font_name, 9)
    pdf.drawRightString(width - margin, 18, "第 1 页")
    pdf.save()
    return buffer.getvalue()
