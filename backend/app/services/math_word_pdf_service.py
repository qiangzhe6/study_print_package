"""Math word-problem worksheet PDF layouts.

Template modes:
- ``exam``    校内试卷样式（班级/姓名/学号、大题标题、分题留白作答区、答案解析页）
- ``standard`` 日常练习（题干 + 答语横线）
- ``blank``   练习册留白（题干 + 多行作答区）
- ``choice``  选择题（选项两列排版）
"""

from io import BytesIO
import re

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.services.layout_primitives import (
    A4_HEIGHT,
    A4_WIDTH,
    MODEL_INK,
    MUTED_INK,
    PAGE_MARGIN,
    RULE_INK,
    draw_dashed_rule,
    wrap_text,
)
from app.services.pdf_service import _register_font

_TEMPLATE_MODES = {"standard", "blank", "exam", "choice"}
_OPTION_PREFIX_RE = re.compile(r"^[A-Da-d]\s*[.、．:：)]\s*")


def _option_line(index: int, option: str) -> str:
    text = str(option or "").strip()
    if _OPTION_PREFIX_RE.match(text):
        return text
    return f"{chr(65 + index)}. {text}"


class _MathWordDoc:
    def __init__(self, grade: str, title: str, exam: bool):
        self.grade = grade
        self.font = _register_font()
        self.buffer = BytesIO()
        self.pdf = canvas.Canvas(self.buffer, pagesize=A4)
        self.page_number = 0
        self.started = False
        self.exam = exam
        self.base_title = title
        self.title = title
        self.content_width = A4_WIDTH - 2 * PAGE_MARGIN
        self.y = A4_HEIGHT - PAGE_MARGIN

    def draw_header(self) -> None:
        pdf = self.pdf
        pdf.setFillColorRGB(0, 0, 0)
        pdf.setFont(self.font, 16)
        pdf.drawCentredString(A4_WIDTH / 2, A4_HEIGHT - PAGE_MARGIN - 4, self.title)
        pdf.setFont(self.font, 9.5)
        if self.exam:
            pdf.drawString(PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 26, f"年级：{self.grade}")
            pdf.drawCentredString(
                A4_WIDTH / 2 + 42,
                A4_HEIGHT - PAGE_MARGIN - 26,
                "班级：____________    姓名：____________    学号：____________",
            )
            pdf.setStrokeColorRGB(0.25, 0.25, 0.25)
            pdf.setLineWidth(0.8)
            pdf.line(PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 34, A4_WIDTH - PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 34)
            self.y = A4_HEIGHT - PAGE_MARGIN - 54
        else:
            pdf.drawString(PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 26, f"年级：{self.grade}")
            pdf.drawRightString(A4_WIDTH - PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 26, "姓名：____________    日期：____________")
            pdf.setStrokeColorRGB(*RULE_INK)
            pdf.setLineWidth(0.6)
            pdf.line(PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 34, A4_WIDTH - PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 34)
            self.y = A4_HEIGHT - PAGE_MARGIN - 50

    def footer(self) -> None:
        self.pdf.setFont(self.font, 9)
        self.pdf.setFillColorRGB(*MUTED_INK)
        self.pdf.drawRightString(A4_WIDTH - PAGE_MARGIN, 20, f"第 {self.page_number} 页")
        self.pdf.setFillColorRGB(0, 0, 0)

    def new_page(self, title: str | None = None) -> None:
        if self.started:
            self.footer()
            self.pdf.showPage()
        self.page_number = 1 if not self.started else self.page_number + 1
        self.started = True
        if title:
            self.title = title
        self.draw_header()

    def ensure_space(self, height: float) -> None:
        if self.y - height < PAGE_MARGIN + 18:
            self.new_page(self.title)

    def finish(self) -> bytes:
        self.footer()
        self.pdf.save()
        return self.buffer.getvalue()


def _draw_stem(doc: _MathWordDoc, item: dict, index: int) -> None:
    stem_lines = wrap_text(f"{index}. {item.get('stem') or ''}", doc.font, 11, doc.content_width)
    doc.pdf.setFillColorRGB(0, 0, 0)
    doc.pdf.setFont(doc.font, 11)
    for line in stem_lines:
        doc.pdf.drawString(PAGE_MARGIN, doc.y, line)
        doc.y -= 18
    doc.y -= 2


def _draw_answer_area(doc: _MathWordDoc, lines: int, *, label: str | None = "答：", spacing: float = 26) -> None:
    pdf = doc.pdf
    pdf.setFont(doc.font, 10)
    pdf.setFillColorRGB(*MUTED_INK)
    for index in range(lines):
        if label and index == 0:
            pdf.drawString(PAGE_MARGIN, doc.y - 10, label)
        draw_dashed_rule(pdf, PAGE_MARGIN + 26, doc.y - 6, A4_WIDTH - PAGE_MARGIN, ink=(0.68, 0.68, 0.68))
        doc.y -= spacing
    pdf.setFillColorRGB(0, 0, 0)


def _render_questions(
    doc: _MathWordDoc,
    items: list[dict],
    mode: str,
    all_calculation: bool = False,
    *,
    embedded: bool = False,
) -> None:
    exam = mode == "exam"
    if mode == "choice":
        section_title = "一、选择题（把正确答案的字母填在括号里）"
    elif all_calculation:
        section_title = (
            f"一、计算练习（共 {len(items)} 小题，请写出计算过程）"
            if exam
            else "一、计算练习（直接写出得数）"
        )
    else:
        section_title = {
            "exam": f"一、应用题（共 {len(items)} 小题，请写出解答过程）",
            "blank": "一、应用题（请列式解答）",
            "standard": "一、应用题（请列式解答）",
        }[mode]
    if not embedded:
        doc.pdf.setFont(doc.font, 11.5)
        doc.pdf.drawString(PAGE_MARGIN, doc.y, section_title)
        doc.y -= 24

    for index, item in enumerate(items, start=1):
        if mode == "choice":
            stem_lines = wrap_text(f"{index}. {item.get('stem') or ''}（    ）", doc.font, 11, doc.content_width)
            options = item.get("options_json")
            option_lines: list[tuple[str, str] | str] = []
            if isinstance(options, list) and options:
                formatted = [_option_line(i, option) for i, option in enumerate(options)]
                if len(formatted) <= 4 and all(len(text) <= 16 for text in formatted):
                    # Two-column option layout like domestic workbooks.
                    left = formatted[0::2]
                    right = formatted[1::2]
                    for row in range(max(len(left), len(right))):
                        option_lines.append((left[row] if row < len(left) else "", right[row] if row < len(right) else ""))
                else:
                    for text in formatted:
                        for wrapped in wrap_text(text, doc.font, 10.5, doc.content_width - 16):
                            option_lines.append(wrapped)
            block_height = (len(stem_lines) + len(option_lines)) * 19 + 14
            doc.ensure_space(block_height)
            doc.pdf.setFont(doc.font, 11)
            for line in stem_lines:
                doc.pdf.drawString(PAGE_MARGIN, doc.y, line)
                doc.y -= 19
            doc.pdf.setFont(doc.font, 10.5)
            for line in option_lines:
                if isinstance(line, tuple):
                    left_text, right_text = line
                    doc.pdf.drawString(PAGE_MARGIN + 18, doc.y, left_text)
                    doc.pdf.drawString(PAGE_MARGIN + doc.content_width / 2 + 6, doc.y, right_text)
                else:
                    doc.pdf.drawString(PAGE_MARGIN + 18, doc.y, line)
                doc.y -= 19
            doc.y -= 8
            continue

        stem_lines = wrap_text(f"{index}. {item.get('stem') or ''}", doc.font, 11, doc.content_width)
        answer_lines = 4 if exam else (3 if mode == "blank" else 2)
        if all_calculation and not exam:
            answer_lines = 1
        spacing = 26 if exam else 24
        block_height = len(stem_lines) * 18 + 4 + answer_lines * spacing + 14
        doc.ensure_space(block_height)
        doc.pdf.setFillColorRGB(0, 0, 0)
        doc.pdf.setFont(doc.font, 11)
        for line in stem_lines:
            doc.pdf.drawString(PAGE_MARGIN, doc.y, line)
            doc.y -= 18
        doc.y -= 4
        if exam:
            _draw_answer_area(doc, 4, label="解：", spacing=26)
        elif all_calculation:
            _draw_answer_area(doc, answer_lines, label="得数：", spacing=24)
        elif mode == "blank":
            _draw_answer_area(doc, 3, label="答：", spacing=24)
        else:
            _draw_answer_area(doc, 2, label="答：", spacing=24)
        doc.y -= 12


def draw_math_word_body(doc, items: list[dict], template_mode: str = "blank") -> None:
    """Draw word-problem questions into an existing flowing document."""
    if template_mode not in _TEMPLATE_MODES:
        template_mode = "standard"
    all_calculation = bool(items) and all(
        str(item.get("question_type") or "").strip() == "计算练习" for item in items
    )
    _render_questions(doc, items, template_mode, all_calculation, embedded=True)


def draw_math_word_answers(doc, items: list[dict], template_mode: str = "blank") -> None:
    """Draw word-problem answers into an existing flowing document."""
    all_calculation = bool(items) and all(
        str(item.get("question_type") or "").strip() == "计算练习" for item in items
    )
    _render_answers(doc, items, template_mode, all_calculation, embedded=True)


def _render_answers(
    doc: _MathWordDoc,
    items: list[dict],
    mode: str,
    all_calculation: bool = False,
    *,
    embedded: bool = False,
) -> None:
    if not embedded:
        doc.exam = False
        doc.title = f"{doc.grade}数学 · {'计算练习' if all_calculation else '应用题'}参考答案与解析"
        doc.new_page(doc.title)
    for index, item in enumerate(items, start=1):
        prefix = f"{index}. 答案：{item.get('answer') or '（未提供）'}"
        lines = wrap_text(prefix, doc.font, 11, doc.content_width)
        if item.get("explanation"):
            lines.extend(wrap_text(f"解析：{item['explanation']}", doc.font, 10, doc.content_width))
        if item.get("knowledge_tags"):
            tags = item["knowledge_tags"]
            tag_text = "、".join(str(tag) for tag in tags) if isinstance(tags, list) else str(tags)
            lines.extend(wrap_text(f"知识点：{tag_text}", doc.font, 9.5, doc.content_width))
        block_height = len(lines) * 18 + 12
        doc.ensure_space(block_height)
        line_y = doc.y
        for line in lines:
            is_note = line.startswith("解析：") or line.startswith("知识点：")
            doc.pdf.setFont(doc.font, 10 if is_note else 11)
            if is_note:
                doc.pdf.setFillColorRGB(*MUTED_INK)
            else:
                doc.pdf.setFillColorRGB(0, 0, 0)
            doc.pdf.drawString(PAGE_MARGIN, line_y, line)
            line_y -= 18
        doc.pdf.setFillColorRGB(0, 0, 0)
        doc.y = line_y - 12


def render_math_word_pdf(
    items: list[dict],
    grade: str,
    template_mode: str = "blank",
    include_answer_sheet: bool = True,
) -> bytes:
    if template_mode not in _TEMPLATE_MODES:
        template_mode = "standard"
    all_calculation = bool(items) and all(
        str(item.get("question_type") or "").strip() == "计算练习" for item in items
    )
    if all_calculation:
        titles = {
            "exam": f"{grade}数学 · 计算专项练习",
            "choice": f"{grade}数学 · 计算选择练习",
            "blank": f"{grade}数学 · 计算练习",
            "standard": f"{grade}数学 · 计算练习",
        }
    else:
        titles = {
            "exam": f"{grade}数学 · 应用题专项练习",
            "choice": f"{grade}数学 · 应用题选择练习",
            "blank": f"{grade}数学 · 应用题练习",
            "standard": f"{grade}数学 · 应用题练习",
        }
    doc = _MathWordDoc(grade, titles[template_mode], exam=template_mode == "exam")
    doc.new_page()
    if template_mode == "exam":
        doc.pdf.setFont(doc.font, 9.5)
        doc.pdf.setFillColorRGB(*MUTED_INK)
        hint = (
            "答题提示：看清运算符号和数字，按运算顺序计算，再把得数写在等号后面。"
            if all_calculation
            else "答题提示：先读题找出已知条件和问题，再列式解答，最后记得写答语。"
        )
        doc.pdf.drawString(PAGE_MARGIN, doc.y, hint)
        doc.pdf.setFillColorRGB(0, 0, 0)
        doc.y -= 22
    _render_questions(doc, items, template_mode, all_calculation)

    if include_answer_sheet:
        _render_answers(doc, items, template_mode, all_calculation)

    return doc.finish()
