"""Unified assembly (智能组卷) PDF renderer.

Selected question types are laid out continuously in one shared A4 flow (no
forced page break between question types), keeping each type's own visual
format: oral math rows, Chinese tianzige grids, English four-line grids,
reading passages and writing grids.  The paper carries one shared header,
continuous page numbers and, when enabled, all answer sections appended at the
end.
"""

from io import BytesIO

from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.services.chinese_pdf_service import (
    _draw_answer_text as _draw_chinese_answer_text,
    draw_chinese_article_answers,
    draw_chinese_article_body,
    draw_chinese_character_row,
    draw_chinese_poem_answers,
    draw_chinese_poem_body,
    draw_chinese_word_answers,
    draw_chinese_word_cell,
)
from app.services.english_pdf_service import (
    draw_english_four_line_answers,
    draw_english_four_line_body,
)
from app.services.english_v11_pdf_service import (
    draw_english_exercise_answers,
    draw_english_exercise_body,
)
from app.services.layout_primitives import (
    A4_HEIGHT,
    A4_WIDTH,
    MUTED_INK,
    PAGE_MARGIN,
    RULE_INK,
    register_latin_font,
    wrap_text,
)
from app.services.math_word_pdf_service import (
    draw_math_word_answers,
    draw_math_word_body,
)
from app.services.pdf_service import _register_font
from app.services.reading_writing_pdf_service import (
    _draw_chinese_writing,
    _draw_english_writing,
    _draw_reading_answers,
    _draw_reading_body,
)

_CN_NUMERALS = ("一", "二", "三", "四", "五", "六", "七", "八", "九", "十")

SECTION_LABELS = {
    "oral": "口算",
    "word": "应用题",
    "character": "生字",
    "dictation": "听写",
    "poem": "古诗文",
    "article": "课文",
    "phrase": "短语",
    "sentence": "句子",
    "exercise": "语法句型",
    "reading": "阅读理解",
    "writing": "作文",
}

# Unified paper header occupies the top area down to this content start.
_CONTENT_TOP = A4_HEIGHT - 94.0
_CONTENT_BOTTOM = 54.0


def _cn_numeral(index: int) -> str:
    if 1 <= index <= len(_CN_NUMERALS):
        return _CN_NUMERALS[index - 1]
    return str(index)


class _AssemblyDoc:
    """Flowing A4 document shared by every assembled section."""

    def __init__(self, grade: str, title: str, subject_label: str, total_pages: int | None = None):
        self.grade = grade
        self.paper_title = title
        self.title = title
        self.subject_label = subject_label
        self.font = _register_font()
        self.latin = register_latin_font(self.font)
        self.buffer = BytesIO()
        self.pdf = canvas.Canvas(self.buffer, pagesize=A4)
        self.page_number = 0
        self.started = False
        self.total_pages = total_pages
        self.content_width = A4_WIDTH - 2 * PAGE_MARGIN
        self.y = _CONTENT_TOP
        self.exam = False

    def draw_header(self) -> None:
        pdf = self.pdf
        pdf.setFillColorRGB(0, 0, 0)
        pdf.setFont(self.font, 15.5)
        pdf.drawCentredString(A4_WIDTH / 2, A4_HEIGHT - 42, self.title)
        pdf.setFont(self.font, 9.5)
        pdf.drawString(PAGE_MARGIN, A4_HEIGHT - 62, f"年级：{self.grade}")
        pdf.drawCentredString(
            A4_WIDTH / 2 + 30,
            A4_HEIGHT - 62,
            "班级：________    姓名：________    学号：________",
        )
        pdf.setStrokeColorRGB(0.25, 0.25, 0.25)
        pdf.setLineWidth(0.7)
        pdf.line(PAGE_MARGIN, A4_HEIGHT - 76, A4_WIDTH - PAGE_MARGIN, A4_HEIGHT - 76)
        self.y = _CONTENT_TOP

    def footer(self) -> None:
        pdf = self.pdf
        pdf.setFont(self.font, 9)
        pdf.setFillColorRGB(*MUTED_INK)
        pdf.drawString(PAGE_MARGIN, 11, self.paper_title)
        page_text = (
            f"第 {self.page_number} 页 / 共 {self.total_pages} 页"
            if self.total_pages
            else f"第 {self.page_number} 页"
        )
        pdf.drawRightString(A4_WIDTH - PAGE_MARGIN, 11, page_text)
        pdf.setFillColorRGB(0, 0, 0)

    def new_page(self, title: str | None = None) -> None:
        if self.started:
            self.footer()
            self.pdf.showPage()
        self.page_number = 1 if not self.started else self.page_number + 1
        self.started = True
        self.draw_header()

    def ensure_space(self, height: float, title: str | None = None) -> None:
        if self.y - height < _CONTENT_BOTTOM:
            self.new_page()

    def text(
        self,
        content: str,
        size: float = 10.5,
        leading: float = 18,
        indent: float = 0,
        *,
        latin: bool = False,
        color: tuple[float, float, float] = (0.05, 0.05, 0.05),
        center: bool = False,
        font: str | None = None,
    ) -> None:
        font_name = font or (self.latin if latin else self.font)
        lines = wrap_text(content, font_name, size, self.content_width - indent)
        self.ensure_space(len(lines) * leading)
        self.pdf.setFont(font_name, size)
        self.pdf.setFillColorRGB(*color)
        for line in lines:
            if center:
                self.pdf.drawCentredString(A4_WIDTH / 2, self.y, line)
            else:
                self.pdf.drawString(PAGE_MARGIN + indent, self.y, line)
            self.y -= leading
        self.pdf.setFillColorRGB(0, 0, 0)

    def finish(self) -> bytes:
        self.footer()
        self.pdf.save()
        return self.buffer.getvalue()


def _draw_section_heading(
    doc: _AssemblyDoc,
    index: int,
    label: str,
    count: int,
    *,
    answer: bool = False,
    min_space: float = 42.0,
) -> None:
    if doc.y < _CONTENT_TOP - 1:
        doc.y -= 16
    doc.ensure_space(max(42.0, min_space))
    heading = f"第{_cn_numeral(index)}部分 {label}（{count}题）"
    if answer:
        heading += "参考答案"
    doc.pdf.setFont(doc.font, 13)
    doc.pdf.setFillColorRGB(0, 0, 0)
    doc.pdf.drawString(PAGE_MARGIN, doc.y, heading)
    doc.pdf.setStrokeColorRGB(*RULE_INK)
    doc.pdf.setLineWidth(0.6)
    doc.pdf.line(PAGE_MARGIN, doc.y - 7, A4_WIDTH - PAGE_MARGIN, doc.y - 7)
    doc.y -= 24


def _math_expression(item: dict) -> str:
    operation = str(item.get("operation") or "")
    left = item.get("left")
    right = item.get("right")
    remainder = item.get("remainder", 0) or 0
    if operation == "add":
        return f"{left} + {right} = "
    if operation == "subtract":
        return f"{left} - {right} = "
    if operation == "multiply":
        return f"{left} × {right} = "
    if remainder:
        return f"{left} ÷ {right} =     （余     ）"
    return f"{left} ÷ {right} = "


def _draw_math_oral_flow(doc: _AssemblyDoc, items: list[dict]) -> None:
    columns = 3
    row_height = 38.0
    col_width = doc.content_width / columns
    for row_start in range(0, len(items), columns):
        row_items = items[row_start:row_start + columns]
        doc.ensure_space(row_height)
        top = doc.y
        doc.pdf.setFont(doc.font, 12)
        doc.pdf.setFillColorRGB(0, 0, 0)
        for col, item in enumerate(row_items):
            number = row_start + col + 1
            doc.pdf.drawString(
                PAGE_MARGIN + col * col_width,
                top - 14,
                f"{number}.  {_math_expression(item)}",
            )
        doc.y = top - row_height


def _draw_math_oral_answers(doc: _AssemblyDoc, items: list[dict]) -> None:
    columns = 4
    row_height = 26.0
    col_width = doc.content_width / columns
    for row_start in range(0, len(items), columns):
        row_items = items[row_start:row_start + columns]
        doc.ensure_space(row_height)
        top = doc.y
        doc.pdf.setFont(doc.font, 10.5)
        doc.pdf.setFillColorRGB(0, 0, 0)
        for col, item in enumerate(row_items):
            number = row_start + col + 1
            operation = str(item.get("operation") or "")
            answer = item.get("answer")
            remainder = item.get("remainder", 0) or 0
            answer_text = (
                f"商 {answer}，余数 {remainder}"
                if operation == "divide" and remainder
                else str(answer)
            )
            doc.pdf.drawString(
                PAGE_MARGIN + col * col_width,
                top - 12,
                f"{number}. {answer_text}",
            )
        doc.y = top - row_height


def _draw_chinese_character_flow(doc: _AssemblyDoc, items: list[dict]) -> None:
    row_height = 84.0
    gap = 6.0
    for item in items:
        doc.ensure_space(row_height + gap)
        y_top = doc.y
        draw_chinese_character_row(doc, item, y_top, row_height)
        doc.y = y_top - row_height - gap


def _draw_chinese_word_flow(doc: _AssemblyDoc, items: list[dict]) -> None:
    columns = 6
    col_width = doc.content_width / columns
    row_height = 64.0
    for row_start in range(0, len(items), columns):
        row_items = items[row_start:row_start + columns]
        doc.ensure_space(row_height)
        y_top = doc.y
        for col, item in enumerate(row_items):
            center_x = PAGE_MARGIN + col * col_width + col_width / 2
            draw_chinese_word_cell(doc, item, center_x, y_top, col_width, row_height, answer=False)
        doc.y = y_top - row_height


_SECTION_MIN_SPACE = {
    "oral": 90.0,
    "word": 130.0,
    "character": 110.0,
    "dictation": 90.0,
    "poem": 130.0,
    "article": 130.0,
    "phrase": 110.0,
    "sentence": 110.0,
    "exercise": 110.0,
    "reading": 150.0,
    "writing": 230.0,
}


def _section_min_space(subject: str, section_type: str) -> float:
    return _SECTION_MIN_SPACE.get(section_type, 42.0)


def _draw_section_body(
    doc: _AssemblyDoc,
    subject: str,
    section_type: str,
    items: list[dict],
) -> None:
    if subject == "math":
        if section_type == "oral":
            _draw_math_oral_flow(doc, items)
        else:
            draw_math_word_body(doc, items, "blank")
        return

    if subject == "chinese":
        if section_type == "character":
            _draw_chinese_character_flow(doc, items)
        elif section_type in ("word", "dictation"):
            _draw_chinese_word_flow(doc, items)
        elif section_type == "poem":
            draw_chinese_poem_body(doc, items, embedded=True)
        elif section_type == "article":
            draw_chinese_article_body(doc, items)
        elif section_type == "reading":
            _draw_reading_body(doc, items, "语文", embedded=True)
        elif section_type == "writing":
            for index, task in enumerate(items):
                if index > 0:
                    doc.y -= 14
                    doc.ensure_space(80)
                _draw_chinese_writing(doc, task)
                doc.y -= 10
        return

    if section_type in ("word", "phrase", "sentence"):
        draw_english_four_line_body(doc, items, 1, include_intro=False)
    elif section_type == "exercise":
        draw_english_exercise_body(doc, items)
    elif section_type == "reading":
        _draw_reading_body(doc, items, "英语", embedded=True)
    elif section_type == "writing":
        for index, task in enumerate(items):
            if index > 0:
                doc.y -= 14
                doc.ensure_space(80)
            _draw_english_writing(doc, task)
            doc.y -= 10


def _section_has_answers(subject: str, section_type: str) -> bool:
    if section_type == "writing":
        return False
    if subject == "math":
        return section_type in ("oral", "word")
    if subject == "chinese":
        return section_type in ("character", "word", "dictation", "poem", "article", "reading")
    return section_type in ("word", "phrase", "sentence", "exercise", "reading")


def _draw_section_answers(
    doc: _AssemblyDoc,
    subject: str,
    section_type: str,
    items: list[dict],
) -> None:
    if subject == "math":
        if section_type == "oral":
            _draw_math_oral_answers(doc, items)
        else:
            draw_math_word_answers(doc, items, "blank")
        return

    if subject == "chinese":
        if section_type == "character":
            _draw_chinese_answer_text(doc, items, "", start_new_page=False)
        elif section_type in ("word", "dictation"):
            draw_chinese_word_answers(doc, items)
        elif section_type == "poem":
            draw_chinese_poem_answers(doc, items)
        elif section_type == "article":
            draw_chinese_article_answers(doc, items)
        elif section_type == "reading":
            _draw_reading_answers(doc, items, doc.grade, "语文", embedded=True)
        return

    if section_type in ("word", "phrase", "sentence"):
        draw_english_four_line_answers(doc, items)
    elif section_type == "exercise":
        draw_english_exercise_answers(doc, items)
    elif section_type == "reading":
        _draw_reading_answers(doc, items, doc.grade, "英语", embedded=True)


def _render_document(
    grade_label: str,
    title: str,
    subject: str,
    sections: list[dict],
    include_answer_sheet: bool,
    total_pages: int | None,
) -> bytes:
    subject_label = {"chinese": "语文", "english": "英语"}.get(subject, "数学")
    doc = _AssemblyDoc(grade_label, title, subject_label, total_pages=total_pages)
    doc.new_page()

    valid_sections: list[tuple[int, dict, list[dict], str]] = []
    section_index = 0
    for section in sections:
        section_type = str(section.get("type") or "")
        items = list(section.get("items") or [])
        if not items:
            continue
        section_index += 1
        label = str(section.get("title") or SECTION_LABELS.get(section_type, section_type or "练习"))
        valid_sections.append((section_index, section, items, label))
        _draw_section_heading(
            doc,
            section_index,
            label,
            len(items),
            min_space=_section_min_space(subject, section_type),
        )
        _draw_section_body(doc, subject, section_type, items)

    if not valid_sections:
        raise ValueError("no pages to assemble")

    if include_answer_sheet:
        answer_sections = [
            entry
            for entry in valid_sections
            if _section_has_answers(subject, str(entry[1].get("type") or ""))
        ]
        if answer_sections:
            doc.title = f"{title} · 参考答案"
            doc.new_page()
            for index, section, items, label in answer_sections:
                _draw_section_heading(doc, index, label, len(items), answer=True)
                _draw_section_answers(doc, subject, str(section.get("type") or ""), items)

    return doc.finish()


def render_assembly_pdf(
    grade_label: str,
    title: str,
    subject: str,
    sections: list[dict],
    include_answer_sheet: bool = True,
) -> bytes:
    """Lay out selected sections continuously into one A4 exam paper PDF.

    ``sections`` items must already contain resolved ``items`` payloads and a
    display ``title``; ``type`` identifies the question type.
    """
    if not sections:
        raise ValueError("no sections to assemble")

    # First pass measures the page count so the second pass can print
    # "第 X 页 / 共 Y 页" in the shared footer.
    draft = _render_document(grade_label, title, subject, sections, include_answer_sheet, None)
    total_pages = len(PdfReader(BytesIO(draft)).pages)
    pdf_bytes = _render_document(
        grade_label, title, subject, sections, include_answer_sheet, total_pages
    )
    return pdf_bytes
