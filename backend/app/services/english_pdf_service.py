from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from app.services.pdf_service import _register_font


TYPE_LABELS = {
    "word": "单词",
    "phrase": "短语",
    "sentence": "句子",
}


def _wrapped_lines(text: str, font_name: str, font_size: int, max_width: float) -> list[str]:
    lines: list[str] = []
    for paragraph in (text or "").splitlines() or [""]:
        line = ""
        for character in paragraph:
            candidate = line + character
            if line and stringWidth(candidate, font_name, font_size) > max_width:
                lines.append(line)
                line = character
            else:
                line = candidate
        lines.append(line)
    return lines


def render_english_pdf(items: list[dict], grade: str, include_answer_sheet: bool = True) -> bytes:
    font_name = _register_font()
    buffer = BytesIO()
    page_width, page_height = A4
    margin = 42
    content_width = page_width - 2 * margin
    pdf = canvas.Canvas(buffer, pagesize=A4)
    page_number = 1
    y = page_height - margin

    def start_page(title: str):
        nonlocal y
        pdf.setFont(font_name, 16)
        pdf.drawCentredString(page_width / 2, page_height - margin, title)
        pdf.setFont(font_name, 10)
        pdf.drawString(margin, page_height - margin - 24, f"年级：{grade}")
        pdf.drawRightString(page_width - margin, page_height - margin - 24, "姓名：________    日期：________")
        y = page_height - margin - 58

    def ensure_space(height: float, title: str):
        nonlocal page_number, y
        if y - height < margin + 18:
            pdf.setFont(font_name, 9)
            pdf.drawRightString(page_width - margin, 18, f"第 {page_number} 页")
            pdf.showPage()
            page_number += 1
            start_page(title)

    def draw_text(text: str, font_size: int = 11, leading: int = 18, title: str = "英语练习"):
        nonlocal y
        lines = _wrapped_lines(text, font_name, font_size, content_width)
        ensure_space(len(lines) * leading, title)
        pdf.setFont(font_name, font_size)
        for line in lines:
            pdf.drawString(margin, y, line)
            y -= leading

    start_page("英语练习")
    for index, item in enumerate(items, start=1):
        item_type = TYPE_LABELS[item["item_type"]]
        ensure_space(62, "英语练习")
        pdf.setFont(font_name, 11)
        pdf.drawString(margin, y, f"{index}.（{item_type}）")
        y -= 22
        pdf.setStrokeColorRGB(0.78, 0.81, 0.85)
        pdf.line(margin + 14, y, page_width - margin, y)
        y -= 21
        pdf.setFont(font_name, 9)
        pdf.drawString(margin + 14, y, "中文释义：____________________________")
        y -= 28

    if include_answer_sheet:
        pdf.setFont(font_name, 9)
        pdf.drawRightString(page_width - margin, 18, f"第 {page_number} 页")
        pdf.showPage()
        page_number += 1
        start_page("英语练习 · 参考内容")
        for index, item in enumerate(items, start=1):
            draw_text(f"{index}. {item['english_text']}（{TYPE_LABELS[item['item_type']]}）", 11, 20, "英语练习 · 参考内容")
            details = []
            if item.get("phonetic"):
                details.append(f"音标：{item['phonetic']}")
            if item.get("part_of_speech"):
                details.append(f"词性：{item['part_of_speech']}")
            if item.get("chinese_meaning"):
                details.append(f"中文释义：{item['chinese_meaning']}")
            if details:
                draw_text("  |  ".join(details), 10, 18, "英语练习 · 参考内容")
            y -= 10

    pdf.setFont(font_name, 9)
    pdf.drawRightString(page_width - margin, 18, f"第 {page_number} 页")
    pdf.save()
    return buffer.getvalue()
