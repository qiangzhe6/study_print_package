"""Reading comprehension and writing worksheet PDF layouts.

- Reading: exam-style passage + numbered questions (with options) + answer page.
- Writing (Chinese): 作文/看图写话试卷 + 方格稿纸（可续页）.
- Writing (English): 写作任务 + 四线三格书写纸（可续页）.
"""

from io import BytesIO
import re

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from app.services.layout_primitives import (
    A4_HEIGHT,
    A4_WIDTH,
    MUTED_INK,
    PAGE_MARGIN,
    RULE_INK,
    TIANZIGE_INK,
    draw_dashed_rule,
    draw_four_line_grid,
    register_latin_font,
    wrap_latin_text,
    wrap_text,
)
from app.services.pdf_service import _register_font

_OPTION_PREFIX_RE = re.compile(r"^[A-Da-d]\s*[.、．:：)]\s*")

ENGLISH_WRITING_HINTS = ("英语", "English", "字母", "单词", "句子", "write", "letter", "sentence", "单词书写", "句子仿写", "字母与单词书写", "情景对话写作", "看图写句子")


def _is_english_writing(task: dict) -> bool:
    if str(task.get("subject_code") or "").lower() == "english":
        return True
    genre = str(task.get("genre") or "")
    return any(hint in genre for hint in ENGLISH_WRITING_HINTS)


def _fit_size(text: str, font_name: str, preferred: float, max_width: float, minimum: float = 6.5) -> float:
    from reportlab.pdfbase.pdfmetrics import stringWidth

    size = preferred
    while size > minimum and stringWidth(text, font_name, size) > max_width:
        size -= 0.5
    return max(size, minimum)


def _option_label(index: int, option: str) -> str:
    text = str(option or "").strip()
    if _OPTION_PREFIX_RE.match(text):
        return text
    return f"{chr(65 + index)}. {text}"


class _Doc:
    def __init__(self, grade: str, subject_label: str, exam: bool = True):
        self.grade = grade
        self.subject_label = subject_label
        self.font = _register_font()
        self.latin = register_latin_font(self.font)
        self.buffer = BytesIO()
        self.pdf = canvas.Canvas(self.buffer, pagesize=A4)
        self.page_number = 0
        self.started = False
        self.exam = exam
        self.title = f"{grade}{subject_label}练习"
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

    def text(
        self,
        content: str,
        size: float = 10.5,
        leading: float = 18,
        indent: float = 0,
        *,
        color: tuple[float, float, float] = (0.05, 0.05, 0.05),
        center: bool = False,
        font: str | None = None,
    ) -> None:
        font_name = font or self.font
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


# ---------------------------------------------------------------------------
# Reading comprehension
# ---------------------------------------------------------------------------
def _draw_reading_body(
    doc: _Doc,
    entries: list[dict],
    subject_label: str,
    *,
    embedded: bool = False,
) -> None:
    section_title = "一、阅读短文，完成练习。" if subject_label == "语文" else "一、Read the passage and answer the questions."
    if not embedded:
        doc.text(section_title, size=11, leading=20)
        doc.y -= 2

    question_counter = 0
    for entry_index, entry in enumerate(entries):
        passage = entry.get("passage") or {}
        questions = entry.get("questions") or []
        if entry_index > 0:
            doc.y -= 8
            doc.ensure_space(80)

        title = str(passage.get("title") or "阅读短文").strip()
        display_title = f"{entry_index + 1}. {title}" if len(entries) > 1 else title
        title_size = _fit_size(display_title, doc.font, 13, doc.content_width)
        doc.pdf.setFont(doc.font, title_size)
        doc.pdf.setFillColorRGB(0, 0, 0)
        doc.pdf.drawCentredString(A4_WIDTH / 2, doc.y, display_title)
        doc.y -= 23

        genre = str(passage.get("genre") or "").strip()
        if genre:
            doc.pdf.setFont(doc.font, 9)
            doc.pdf.setFillColorRGB(*MUTED_INK)
            doc.pdf.drawCentredString(A4_WIDTH / 2, doc.y, f"（{genre}）")
            doc.pdf.setFillColorRGB(0, 0, 0)
            doc.y -= 16

        body = str(passage.get("body") or "").strip()
        paragraphs = [part.strip() for part in re.split(r"\n+", body) if part.strip()] or [body]
        body_font = doc.latin if subject_label == "英语" else doc.font
        for paragraph_index, paragraph in enumerate(paragraphs):
            # First-line indent of two Chinese characters for Chinese passages.
            indent = 0 if subject_label == "英语" else 2
            size = 10.5
            leading = 19
            if subject_label == "英语":
                lines = wrap_latin_text(paragraph, body_font, size, doc.content_width)
            else:
                lines = wrap_text(paragraph, body_font, size, doc.content_width - indent * size)
            doc.ensure_space(len(lines) * leading + 4)
            doc.pdf.setFont(body_font, size)
            doc.pdf.setFillColorRGB(0.05, 0.05, 0.05)
            for line_index, line in enumerate(lines):
                offset = (indent * size) if line_index == 0 else 0
                doc.pdf.drawString(PAGE_MARGIN + offset, doc.y, line)
                doc.y -= leading
            if paragraph_index < len(paragraphs) - 1:
                doc.y -= 2
        doc.pdf.setFillColorRGB(0, 0, 0)
        doc.y -= 12

        question_header = "二、根据短文内容完成练习。" if subject_label == "语文" else "二、Choose or write the best answer."
        if not embedded:
            doc.text(question_header, size=11, leading=20)
            doc.y -= 4

        for question in questions:
            question_counter += 1
            question_text = str(question.get("question_text") or "").strip()
            question_type = str(question.get("question_type") or "").strip()
            points = question.get("points")
            meta_bits = []
            if question_type:
                meta_bits.append(question_type)
            if points not in (None, ""):
                meta_bits.append(f"{points}分")
            meta = f"（{'，'.join(meta_bits)}）" if meta_bits else ""
            stem = f"{question_counter}. {question_text}{meta}"
            if subject_label == "英语":
                lines = wrap_latin_text(stem, doc.font, 11, doc.content_width)
            else:
                lines = wrap_text(stem, doc.font, 11, doc.content_width)
            options = question.get("options_json")
            option_entries: list[tuple[str, str] | str] = []
            if isinstance(options, list) and options:
                formatted = [_option_label(opt_index, option) for opt_index, option in enumerate(options)]
                is_choice = "选择" in question_type or "choice" in question_type.lower()
                if len(formatted) <= 4 and all(len(text) <= 14 for text in formatted):
                    left = formatted[0::2]
                    right = formatted[1::2]
                    for row in range(max(len(left), len(right))):
                        option_entries.append((left[row] if row < len(left) else "", right[row] if row < len(right) else ""))
                else:
                    for text in formatted:
                        option_entries.append(text)
            is_choice_question = "选择" in question_type or "choice" in question_type.lower()
            answer_lines = 0 if (is_choice_question and option_entries) else (1 if subject_label == "英语" else 2)
            if is_choice_question and not option_entries:
                answer_lines = 1
            block_height = len(lines) * 19 + len(option_entries) * 19 + answer_lines * 26 + 16
            doc.ensure_space(block_height)
            doc.pdf.setFont(doc.font, 11)
            doc.pdf.setFillColorRGB(0, 0, 0)
            for line in lines:
                doc.pdf.drawString(PAGE_MARGIN, doc.y, line)
                doc.y -= 19
            doc.pdf.setFont(doc.font, 10.5)
            doc.pdf.setFillColorRGB(0.12, 0.12, 0.12)
            for option in option_entries:
                if isinstance(option, tuple):
                    left_text, right_text = option
                    doc.pdf.drawString(PAGE_MARGIN + 18, doc.y, left_text)
                    doc.pdf.drawString(PAGE_MARGIN + doc.content_width / 2 + 6, doc.y, right_text)
                else:
                    doc.pdf.drawString(PAGE_MARGIN + 18, doc.y, option)
                doc.y -= 19
            doc.pdf.setFillColorRGB(0, 0, 0)
            if answer_lines:
                doc.y -= 4
                for line_index in range(answer_lines):
                    draw_dashed_rule(
                        doc.pdf,
                        PAGE_MARGIN + 18,
                        doc.y - 8,
                        A4_WIDTH - PAGE_MARGIN,
                        ink=(0.68, 0.68, 0.68),
                    )
                    if line_index == 0 and subject_label == "语文":
                        doc.pdf.setFont(doc.font, 9.5)
                        doc.pdf.setFillColorRGB(*MUTED_INK)
                        doc.pdf.drawString(PAGE_MARGIN + 18, doc.y - 2, "答：")
                        doc.pdf.setFillColorRGB(0, 0, 0)
                    doc.y -= 26
            doc.y -= 10


def _draw_reading_answers(
    doc: _Doc,
    entries: list[dict],
    grade: str,
    subject_label: str,
    *,
    embedded: bool = False,
) -> None:
    if not embedded:
        doc.title = f"{grade}{subject_label} · 阅读理解参考答案"
        doc.new_page()
    question_counter = 0
    for entry_index, entry in enumerate(entries):
        questions = entry.get("questions") or []
        if len(entries) > 1:
            title = str((entry.get("passage") or {}).get("title") or f"短文{entry_index + 1}").strip()
            doc.ensure_space(30)
            doc.text(f"短文 {entry_index + 1}：{title}", size=11, leading=19)
        for question in questions:
            question_counter += 1
            answer_text = str(question.get("answer") or "（未提供）").strip()
            heading = f"{question_counter}. 答案：{answer_text}"
            lines = wrap_text(heading, doc.font, 10.5, doc.content_width)
            if question.get("explanation"):
                lines.extend(wrap_text(f"解析：{question['explanation']}", doc.font, 10, doc.content_width))
            doc.ensure_space(len(lines) * 18 + 12)
            for line in lines:
                is_note = line.startswith("解析：")
                doc.pdf.setFont(doc.font, 10 if is_note else 10.5)
                doc.pdf.setFillColorRGB(*(MUTED_INK if is_note else (0.05, 0.05, 0.05)))
                doc.pdf.drawString(PAGE_MARGIN, doc.y, line)
                doc.y -= 18
            doc.pdf.setFillColorRGB(0, 0, 0)
            doc.y -= 10


def render_reading_batch_pdf(
    entries: list[dict],
    grade: str,
    include_answer_sheet: bool = True,
    template_mode: str | None = None,
    subject_code: str = "chinese",
) -> bytes:
    """Render one or more reading passages (with questions) into one PDF."""
    subject_label = "英语" if str(subject_code).lower() == "english" else "语文"
    doc = _Doc(grade, subject_label)
    doc.exam = True
    doc.title = f"{grade}{subject_label} · 阅读理解练习"
    doc.new_page()
    _draw_reading_body(doc, entries, subject_label)
    if include_answer_sheet:
        _draw_reading_answers(doc, entries, grade, subject_label)
    return doc.finish()


def render_reading_pdf(
    passage: dict,
    questions: list[dict],
    grade: str,
    include_answer_sheet: bool = True,
    template_mode: str | None = None,
    subject_code: str = "chinese",
) -> bytes:
    return render_reading_batch_pdf(
        [{"passage": passage, "questions": questions}],
        grade,
        include_answer_sheet=include_answer_sheet,
        template_mode=template_mode,
        subject_code=subject_code,
    )


# ---------------------------------------------------------------------------
# Writing
# ---------------------------------------------------------------------------
def _draw_chinese_prompt(doc: _Doc, task: dict) -> None:
    title_or_prompt = str(task.get("title_or_prompt") or "作文练习").strip()
    prompt_lines = wrap_text(title_or_prompt, doc.font, 12.5, doc.content_width)
    doc.ensure_space(len(prompt_lines) * 21 + 60)
    doc.pdf.setFont(doc.font, 12.5)
    doc.pdf.setFillColorRGB(0, 0, 0)
    for line in prompt_lines:
        doc.pdf.drawString(PAGE_MARGIN, doc.y, line)
        doc.y -= 21
    doc.y -= 2
    details: list[str] = []
    if task.get("requirements"):
        details.append(f"要求：{task['requirements']}")
    if task.get("suggested_length"):
        details.append(f"字数：{task['suggested_length']}")
    picture_prompt = str(task.get("picture_prompt") or "").strip()
    is_picture = "看图" in str(task.get("genre") or "") or bool(picture_prompt)
    if is_picture and not picture_prompt:
        details.append("提示：仔细观察图画，把图意写清楚，注意语句通顺、标点正确。")
    for detail in details:
        for line in wrap_text(detail, doc.font, 10, doc.content_width):
            doc.ensure_space(17)
            doc.pdf.setFont(doc.font, 10)
            doc.pdf.setFillColorRGB(*MUTED_INK)
            doc.pdf.drawString(PAGE_MARGIN, doc.y, line)
            doc.pdf.setFillColorRGB(0, 0, 0)
            doc.y -= 17
    if picture_prompt:
        doc.y -= 4
        box_lines = wrap_text(f"看图提示：{picture_prompt}", doc.font, 10, doc.content_width - 24)
        box_height = len(box_lines) * 17 + 20
        doc.ensure_space(box_height + 8)
        top = doc.y
        doc.pdf.setStrokeColorRGB(*TIANZIGE_INK)
        doc.pdf.setLineWidth(0.7)
        doc.pdf.rect(PAGE_MARGIN, top - box_height, doc.content_width, box_height, stroke=1, fill=0)
        line_y = top - 18
        doc.pdf.setFont(doc.font, 10)
        for line in box_lines:
            doc.pdf.drawString(PAGE_MARGIN + 12, line_y, line)
            line_y -= 17
        doc.y = top - box_height - 10
    doc.y -= 2


def _draw_chinese_grid(doc: _Doc, rows: int) -> None:
    cols = 22
    cell = 22.0
    grid_width = cols * cell
    start_x = PAGE_MARGIN + (doc.content_width - grid_width) / 2
    rows_per_page = max(1, int((doc.y - (PAGE_MARGIN + 22)) // cell))
    remaining = max(1, rows)
    while remaining > 0:
        rows_this_page = min(rows_per_page, remaining)
        if doc.y - rows_this_page * cell < PAGE_MARGIN + 22:
            if doc.y < A4_HEIGHT - PAGE_MARGIN - 120:
                doc.new_page(f"{doc.grade}{doc.subject_label} · 作文稿纸（续页）")
                rows_per_page = max(1, int((doc.y - (PAGE_MARGIN + 22)) // cell))
                rows_this_page = min(rows_per_page, remaining)
        doc.pdf.setStrokeColorRGB(*TIANZIGE_INK)
        doc.pdf.setLineWidth(0.55)
        top = doc.y
        for row in range(rows_this_page):
            y = top - row * cell
            doc.pdf.line(start_x, y, start_x + grid_width, y)
            doc.pdf.line(start_x, y - cell, start_x + grid_width, y - cell)
            for col in range(cols + 1):
                x = start_x + col * cell
                doc.pdf.line(x, y, x, y - cell)
        doc.y = top - rows_this_page * cell - 6
        remaining -= rows_this_page
        if remaining > 0:
            doc.new_page(f"{doc.grade}{doc.subject_label} · 作文稿纸（续页）")


def _chinese_rows_per_page(doc: _Doc) -> int:
    cell = 22.0
    return max(1, int((doc.y - (PAGE_MARGIN + 22)) // cell))


def _draw_chinese_writing(doc: _Doc, task: dict) -> None:
    _draw_chinese_prompt(doc, task)
    raw_rows = task.get("writing_lines")
    try:
        rows = int(raw_rows) if raw_rows not in (None, "") else 0
    except (TypeError, ValueError):
        rows = 0
    if rows > 0:
        rows = max(8, min(rows, 120))
    # Fill the remaining space of the current page with tianzige cells so a
    # one-prompt-per-page composition sheet does not leave most of it blank.
    available = _chinese_rows_per_page(doc)
    if available < 6:
        doc.new_page(f"{doc.grade}{doc.subject_label} · 作文稿纸（续页）")
        available = _chinese_rows_per_page(doc)
    rows = max(rows, available)
    _draw_chinese_grid(doc, rows)


def _draw_english_prompt(doc: _Doc, task: dict) -> None:
    title_or_prompt = str(task.get("title_or_prompt") or "Writing Practice").strip()
    prompt_lines = wrap_text(title_or_prompt, doc.font, 12, doc.content_width)
    doc.ensure_space(len(prompt_lines) * 20 + 56)
    doc.pdf.setFont(doc.font, 12)
    doc.pdf.setFillColorRGB(0, 0, 0)
    for line in prompt_lines:
        doc.pdf.drawString(PAGE_MARGIN, doc.y, line)
        doc.y -= 20
    doc.y -= 2
    details: list[str] = []
    if task.get("requirements"):
        details.append(f"要求：{task['requirements']}")
    if task.get("suggested_length"):
        details.append(f"篇幅：{task['suggested_length']}")
    if task.get("picture_prompt"):
        details.append(f"提示：{task['picture_prompt']}")
    for detail in details:
        for line in wrap_text(detail, doc.font, 10, doc.content_width):
            doc.ensure_space(17)
            doc.pdf.setFont(doc.font, 10)
            doc.pdf.setFillColorRGB(*MUTED_INK)
            doc.pdf.drawString(PAGE_MARGIN, doc.y, line)
            doc.pdf.setFillColorRGB(0, 0, 0)
            doc.y -= 17
    doc.y -= 4


def _draw_english_writing(doc: _Doc, task: dict) -> None:
    _draw_english_prompt(doc, task)
    raw_rows = task.get("writing_lines")
    try:
        rows = int(raw_rows) if raw_rows not in (None, "") else 14
    except (TypeError, ValueError):
        rows = 14
    rows = max(8, min(rows, 40))
    gap = 10.0
    row_height = gap * 3 + 12
    rows_per_page = max(1, int((doc.y - (PAGE_MARGIN + 22)) // row_height))
    remaining = rows
    while remaining > 0:
        if doc.y - min(remaining, rows_per_page) * row_height < PAGE_MARGIN + 22:
            doc.new_page(f"{doc.grade}{doc.subject_label} · 写作练习（续页）")
            rows_per_page = max(1, int((doc.y - (PAGE_MARGIN + 22)) // row_height))
        draw_count = min(rows_per_page, remaining)
        for _ in range(draw_count):
            grid_top = doc.y
            draw_four_line_grid(doc.pdf, PAGE_MARGIN, grid_top, doc.content_width, line_gap=gap)
            doc.y = grid_top - gap * 3 - 12
        remaining -= draw_count
        if remaining > 0:
            doc.new_page(f"{doc.grade}{doc.subject_label} · 写作练习（续页）")


def render_writing_pdf(task: dict, grade: str, template_mode: str | None = None) -> bytes:
    is_english = _is_english_writing(task)
    if is_english:
        doc = _Doc(grade, "英语")
        doc.exam = True
        doc.title = f"{grade}英语 · 写作练习"
        doc.new_page()
        _draw_english_writing(doc, task)
    else:
        doc = _Doc(grade, "语文")
        doc.exam = True
        doc.title = f"{grade}语文 · 作文练习"
        doc.new_page()
        _draw_chinese_writing(doc, task)
    return doc.finish()


def render_writing_batch_pdf(
    tasks: list[dict],
    grade: str,
    template_mode: str | None = None,
    subject_code: str | None = None,
) -> bytes:
    """Render one or more writing tasks into one PDF, one task per page start."""
    if not tasks:
        tasks = [{"title_or_prompt": "写作练习", "subject_code": subject_code or "chinese"}]
    if subject_code == "english":
        is_english = True
    elif subject_code == "chinese":
        is_english = False
    else:
        is_english = _is_english_writing(tasks[0])
    doc = _Doc(grade, "英语" if is_english else "语文")
    doc.exam = True
    doc.title = f"{grade}{doc.subject_label} · {'写作练习' if is_english else '作文练习'}"
    for index, task in enumerate(tasks):
        if index == 0:
            doc.new_page(doc.title)
        else:
            doc.new_page(f"{doc.title}（第 {index + 1} 题）")
        if is_english:
            _draw_english_writing(doc, task)
        else:
            _draw_chinese_writing(doc, task)
    return doc.finish()
