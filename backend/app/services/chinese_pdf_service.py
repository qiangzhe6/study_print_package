from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfgen import canvas

from app.services.pdf_service import _register_font


TYPE_LABELS = {
    "character": "生字",
    "word": "词语",
    "poem": "古诗文",
    "article": "课文",
    "dictation": "听写",
}


def _wrapped_lines(text: str, font_name: str, font_size: int, max_width: float) -> list[str]:
    lines: list[str] = []
    for paragraph in (text or "").splitlines() or [""]:
        line = ""
        for character in paragraph:
            candidate = line + character
            if line and pdfmetrics.stringWidth(candidate, font_name, font_size) > max_width:
                lines.append(line)
                line = character
            else:
                line = candidate
        lines.append(line)
    return lines


def render_chinese_pdf(items: list[dict], grade: str, include_answer_sheet: bool = True) -> bytes:
    font_name = _register_font()
    buffer = BytesIO()
    page_width, page_height = A4
    margin = 42
    content_width = page_width - 2 * margin
    canvas_pdf = canvas.Canvas(buffer, pagesize=A4)
    page_number = 1
    y = page_height - margin

    def start_page(title: str):
        nonlocal y
        canvas_pdf.setFont(font_name, 16)
        canvas_pdf.drawCentredString(page_width / 2, page_height - margin, title)
        canvas_pdf.setFont(font_name, 10)
        canvas_pdf.drawString(margin, page_height - margin - 24, f"年级：{grade}")
        canvas_pdf.drawRightString(page_width - margin, page_height - margin - 24, "姓名：________    日期：________")
        y = page_height - margin - 58

    def ensure_space(height: float, title: str):
        nonlocal page_number, y
        if y - height < margin + 18:
            canvas_pdf.setFont(font_name, 9)
            canvas_pdf.drawRightString(page_width - margin, 18, f"第 {page_number} 页")
            canvas_pdf.showPage()
            page_number += 1
            start_page(title)

    def draw_text(text: str, font_size: int = 11, leading: int = 18, title: str = "语文练习"):
        nonlocal y
        lines = _wrapped_lines(text, font_name, font_size, content_width)
        ensure_space(len(lines) * leading, title)
        canvas_pdf.setFont(font_name, font_size)
        for line in lines:
            canvas_pdf.drawString(margin, y, line)
            y -= leading

    start_page("语文练习")
    for index, item in enumerate(items, start=1):
        item_title = item.get("title") or item.get("lesson_name") or TYPE_LABELS[item["item_type"]]
        label = TYPE_LABELS[item["item_type"]]
        draw_text(f"{index}. {item_title}（{label}）", font_size=11, leading=18)
        ensure_space(38, "语文练习")
        canvas_pdf.setFont(font_name, 10)
        canvas_pdf.drawString(margin + 14, y, "默写 / 抄写：")
        y -= 24
        blank_lines = 2 if item["item_type"] in ("poem", "article") else 1
        for _ in range(blank_lines):
            ensure_space(22, "语文练习")
            canvas_pdf.setStrokeColorRGB(0.78, 0.81, 0.85)
            canvas_pdf.line(margin + 14, y, page_width - margin, y)
            y -= 23
        y -= 7

    if include_answer_sheet:
        canvas_pdf.setFont(font_name, 9)
        canvas_pdf.drawRightString(page_width - margin, 18, f"第 {page_number} 页")
        canvas_pdf.showPage()
        page_number += 1
        start_page("语文练习 · 参考内容")
        for index, item in enumerate(items, start=1):
            answer_title = item.get("title") or item.get("lesson_name") or TYPE_LABELS[item["item_type"]]
            section_title = f"{index}. {answer_title}（{TYPE_LABELS[item['item_type']]}）"
            draw_text(section_title, font_size=11, leading=20, title="语文练习 · 参考内容")
            draw_text(item["content"], font_size=11, leading=18, title="语文练习 · 参考内容")
            if item.get("pinyin"):
                draw_text(f"拼音：{item['pinyin']}", font_size=9, leading=15, title="语文练习 · 参考内容")
            if item.get("annotation"):
                draw_text(f"注释：{item['annotation']}", font_size=9, leading=15, title="语文练习 · 参考内容")
            y -= 10

    canvas_pdf.setFont(font_name, 9)
    canvas_pdf.drawRightString(page_width - margin, 18, f"第 {page_number} 页")
    canvas_pdf.save()
    return buffer.getvalue()
