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
