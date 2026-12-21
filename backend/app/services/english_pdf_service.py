"""English worksheet PDF layouts for domestic primary-school printing.

Supported template modes:
- ``four_line``  四线三格书写练习（首行示范 + 灰色描红）
- ``exam``       词句默写检测卷（试卷抬头 + 四线三格答题格 + 答案页）
- ``standard``   兼容旧版简洁默写版式
"""

from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from app.services.layout_primitives import (
    A4_HEIGHT,
    A4_WIDTH,
    MODEL_INK,
    MUTED_INK,
    PAGE_MARGIN,
    RULE_INK,
    TRACE_INK,
    draw_four_line_grid,
    draw_four_line_text,
    register_latin_font,
    wrap_text,
)
from app.services.pdf_service import _register_font

TYPE_LABELS = {
    "word": "单词",
    "phrase": "短语",
    "sentence": "句子",
}
ENGLISH_TEMPLATE_MODES = {"four_line", "exam", "standard"}

GRID_GAP = 9.5


def _fit_size(text: str, font_name: str, preferred: float, max_width: float, minimum: float = 7.0) -> float:
    size = preferred
    while size > minimum and stringWidth(text, font_name, size) > max_width:
        size -= 0.5
    return max(size, minimum)


def _auto_mode(items: list[dict]) -> str:
    types = {item.get("item_type") for item in items}
    if not types:
        return "standard"
    return "four_line"


def _expand_english_items(items: list[dict], repetitions: int) -> list[dict]:
    """Repeat each word/phrase/sentence for the chosen 遍数."""
    times = max(1, min(10, int(repetitions or 1)))
    if times == 1:
        return list(items)
    expanded: list[dict] = []
    for item in items:
        expanded.extend([item] * times)
    return expanded


class _EnglishDoc:
    def __init__(self, grade: str):
        self.grade = grade
        self.font = _register_font()
        self.latin = register_latin_font(self.font)
        self.buffer = BytesIO()
        self.pdf = canvas.Canvas(self.buffer, pagesize=A4)
        self.page_number = 0
        self.started = False
        self.exam = False
        self.title = f"{grade}英语练习"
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
        if self.y - height < PAGE_MARGIN + 20:
            current_title = self.title
            self.new_page(current_title)

    def text(
        self,
        content: str,
        size: float = 10.5,
        leading: float = 18,
        indent: float = 0,
        *,
        latin: bool = False,
        color: tuple[float, float, float] = (0.05, 0.05, 0.05),
    ) -> None:
        font = self.latin if latin else self.font
        lines = wrap_text(content, font, size, self.content_width - indent)
        self.ensure_space(len(lines) * leading)
        self.pdf.setFont(font, size)
        self.pdf.setFillColorRGB(*color)
        for line in lines:
            self.pdf.drawString(PAGE_MARGIN + indent, self.y, line)
            self.y -= leading
        self.pdf.setFillColorRGB(0, 0, 0)

    def finish(self) -> bytes:
        self.footer()
        self.pdf.save()
        return self.buffer.getvalue()


def _draw_heading(doc: _EnglishDoc, item: dict, index: int) -> None:
    pdf = doc.pdf
    pdf.setFillColorRGB(0, 0, 0)
    number_text = f"{index}. "
    number_width = stringWidth(number_text, doc.latin, 11.5) if doc.latin != doc.font else stringWidth(number_text, doc.font, 11.5)
    pdf.setFont(doc.latin, 11.5)
    pdf.drawString(PAGE_MARGIN, doc.y, number_text)

    english = str(item.get("english_text") or "").strip()
    phonetic = str(item.get("phonetic") or "").strip()
    pos = str(item.get("part_of_speech") or "").strip()
    meaning = str(item.get("chinese_meaning") or "").strip()

    right_extra: list[str] = []
    if meaning:
        right_extra.append(meaning)
    forms: list[str] = []
    if str(item.get("plural_form") or "").strip():
        forms.append(f"复数：{item['plural_form'].strip()}")
    if str(item.get("past_form") or "").strip():
        forms.append(f"过去式：{item['past_form'].strip()}")
    left_budget = doc.content_width * 0.58 - number_width
    if right_extra:
        right_width = doc.content_width * 0.36
        right_text = "；".join(right_extra) + (f"（{'，'.join(forms)}）" if forms else "")
        right_size = _fit_size(right_text, doc.font, 9.5, right_width)
        pdf.setFont(doc.font, right_size)
        pdf.setFillColorRGB(*MUTED_INK)
        pdf.drawRightString(A4_WIDTH - PAGE_MARGIN, doc.y, right_text)
        pdf.setFillColorRGB(0, 0, 0)
    elif forms:
        right_text = "；".join(forms)
        right_size = _fit_size(right_text, doc.font, 9.0, doc.content_width * 0.36)
        pdf.setFont(doc.font, right_size)
        pdf.setFillColorRGB(*MUTED_INK)
        pdf.drawRightString(A4_WIDTH - PAGE_MARGIN, doc.y, right_text)
        pdf.setFillColorRGB(0, 0, 0)

    extras = []
    if phonetic:
        extras.append(f"/{phonetic.strip('/')}/")
    if pos:
        extras.append(pos)
    english_full = english + (f"  {' '.join(extras)}" if extras else "")
    english_size = _fit_size(english_full, doc.latin, 11.5, left_budget)
    pdf.setFont(doc.latin, english_size)
    pdf.drawString(PAGE_MARGIN + number_width, doc.y, english_full)
    doc.y -= 18


def draw_english_four_line_body(
    doc: _EnglishDoc,
    items: list[dict],
    repetitions: int = 1,
    *,
    include_intro: bool = True,
) -> None:
    practice_items = _expand_english_items(items, repetitions)
    times = max(1, min(10, int(repetitions or 1)))
    if include_intro:
        doc.text(
            "书写要求：字母写满中格，注意上伸下延；单词先看示范，再沿灰色例词描红，最后独立书写。",
            size=9.5,
            leading=16,
            color=MUTED_INK,
        )
        doc.y -= 4
    line_size = 13.0
    for index, item in enumerate(practice_items, start=1):
        source_index = (index - 1) // times + 1
        item_type = str(item.get("item_type") or "word")
        english = str(item.get("english_text") or "").strip()
        phonetic = str(item.get("phonetic") or "").strip()
        pos = str(item.get("part_of_speech") or "").strip()
        meaning = str(item.get("chinese_meaning") or "").strip()

        if item_type == "word":
            doc.ensure_space(122)
            left_text = f"{index}. {english}"
            if phonetic:
                left_text += f"  /{phonetic.strip('/')}/"
            if pos:
                left_text += f"  {pos}"
            left_size = _fit_size(left_text, doc.latin, 11, doc.content_width * 0.58)
            doc.pdf.setFont(doc.latin, left_size)
            doc.pdf.setFillColorRGB(0, 0, 0)
            doc.pdf.drawString(PAGE_MARGIN, doc.y, left_text)
            forms: list[str] = []
            if str(item.get("plural_form") or "").strip():
                forms.append(f"复数：{item['plural_form'].strip()}")
            if str(item.get("past_form") or "").strip():
                forms.append(f"过去式：{item['past_form'].strip()}")
            right_bits = []
            if meaning:
                right_bits.append(meaning)
            if forms:
                right_bits.append(f"（{'，'.join(forms)}）")
            if right_bits:
                right_text = "  ".join(right_bits)
                right_size = _fit_size(right_text, doc.font, 10, doc.content_width * 0.40)
                doc.pdf.setFont(doc.font, right_size)
                doc.pdf.setFillColorRGB(*MUTED_INK)
                doc.pdf.drawRightString(A4_WIDTH - PAGE_MARGIN, doc.y, right_text)
                doc.pdf.setFillColorRGB(0, 0, 0)
            doc.y -= 18

            text_width = doc.content_width - 24
            fitted = _fit_size(english, doc.latin, line_size, text_width, minimum=8.0)
            # 示范行
            grid_top = doc.y
            draw_four_line_grid(doc.pdf, PAGE_MARGIN, grid_top, doc.content_width, line_gap=GRID_GAP)
            draw_four_line_text(doc.pdf, PAGE_MARGIN + 12, grid_top, english, doc.latin, fitted, line_gap=GRID_GAP, color=MODEL_INK)
            doc.y = grid_top - GRID_GAP * 3 - 5
            # 描红行
            grid_top = doc.y
            draw_four_line_grid(doc.pdf, PAGE_MARGIN, grid_top, doc.content_width, line_gap=GRID_GAP)
            draw_four_line_text(doc.pdf, PAGE_MARGIN + 12, grid_top, english, doc.latin, fitted, line_gap=GRID_GAP, color=TRACE_INK)
            doc.y = grid_top - GRID_GAP * 3 - 5
            # 独立书写行
            grid_top = doc.y
            draw_four_line_grid(doc.pdf, PAGE_MARGIN, grid_top, doc.content_width, line_gap=GRID_GAP)
            doc.y = grid_top - GRID_GAP * 3 - 14
            continue

        # 短语 / 句子：中英混合方向
        en_to_zh = source_index % 2 == 1
        label = TYPE_LABELS.get(item_type, "英语")
        if en_to_zh:
            doc.ensure_space(58)
            prefix = f"{index}. [{label}] "
            doc.pdf.setFont(doc.font, 11.5)
            doc.pdf.setFillColorRGB(0, 0, 0)
            doc.pdf.drawString(PAGE_MARGIN, doc.y, prefix)
            prefix_width = stringWidth(prefix, doc.font, 11.5)
            size = _fit_size(english, doc.latin, 11.5, doc.content_width - prefix_width, minimum=8.0)
            doc.pdf.setFont(doc.latin, size)
            doc.pdf.drawString(PAGE_MARGIN + prefix_width, doc.y, english)
            doc.y -= 17
            doc.pdf.setFont(doc.font, 10.5)
            doc.pdf.drawString(PAGE_MARGIN, doc.y, "中文：")
            doc.pdf.setStrokeColorRGB(*RULE_INK)
            doc.pdf.setLineWidth(0.6)
            doc.pdf.line(PAGE_MARGIN + 34, doc.y - 3, A4_WIDTH - PAGE_MARGIN, doc.y - 3)
            doc.y -= 30
        else:
            doc.ensure_space(96)
            prompt_text = meaning or english
            heading = f"{index}. [{label}] {prompt_text}"
            size = _fit_size(heading, doc.font, 11.5, doc.content_width)
            doc.pdf.setFont(doc.font, size)
            doc.pdf.setFillColorRGB(0, 0, 0)
            doc.pdf.drawString(PAGE_MARGIN, doc.y, heading)
            doc.y -= 16
            for _ in range(2):
                grid_top = doc.y
                draw_four_line_grid(doc.pdf, PAGE_MARGIN, grid_top, doc.content_width, line_gap=GRID_GAP)
                doc.y = grid_top - GRID_GAP * 3 - 8
            doc.y -= 6



def draw_english_four_line_answers(doc: _EnglishDoc, items: list[dict]) -> None:
    for index, item in enumerate(items, start=1):
        doc.ensure_space(58)
        english = str(item.get("english_text") or "").strip()
        item_type_label = TYPE_LABELS.get(item.get("item_type"), "英语")
        doc.text(f"{index}. {english}（{item_type_label}）", size=11, leading=19)
        details: list[str] = []
        if item.get("phonetic"):
            details.append(f"音标：/{str(item['phonetic']).strip('/')}/")
        if item.get("part_of_speech"):
            details.append(f"词性：{item['part_of_speech']}")
        if item.get("chinese_meaning"):
            details.append(f"中文释义：{item['chinese_meaning']}")
        if item.get("plural_form"):
            details.append(f"复数：{item['plural_form']}")
        if item.get("past_form"):
            details.append(f"过去式：{item['past_form']}")
        if details:
            doc.text("    ".join(details), size=9.5, leading=16, indent=14, color=MUTED_INK)
        if item.get("example_sentence"):
            doc.text(f"例句：{item['example_sentence']}", size=9.5, leading=16, indent=14, color=MUTED_INK)
        doc.y -= 7


def _render_four_line(
    doc: _EnglishDoc,
    items: list[dict],
    include_answer_sheet: bool,
    repetitions: int = 1,
) -> bytes:
    """英语四线三格练习。

    * 单词：英文 + 中文释义 + 音标/词性 + 示范 / 描红 / 独立书写三行四线三格。
    * 短语与句子：中英混合方向，交替“看英文写中文”和“看中文写英文”。
    """
    doc.exam = False
    doc.title = f"{doc.grade}英语 · 四线三格书写练习"
    doc.new_page()
    draw_english_four_line_body(doc, items, repetitions, include_intro=True)
    if include_answer_sheet:
        doc.new_page(f"{doc.grade}英语 · 词汇与句型参考")
        draw_english_four_line_answers(doc, items)
    return doc.finish()


def _render_exam(
    doc: _EnglishDoc,
    items: list[dict],
    include_answer_sheet: bool,
    repetitions: int = 1,
) -> bytes:
    original_items = list(items)
    practice_items = _expand_english_items(items, repetitions)
    doc.exam = True
    doc.title = f"{doc.grade}英语 · 词句默写检测卷"
    doc.new_page()
    doc.text("一、看中文提示，在四线三格中写出对应的英文单词或句子。", size=11, leading=20)
    doc.y -= 4

    for index, item in enumerate(practice_items, start=1):
        doc.ensure_space(76)
        pdf = doc.pdf
        pdf.setFillColorRGB(0, 0, 0)
        prompt_parts = [f"{index}. "]
        if item.get("chinese_meaning"):
            prompt_parts.append(str(item["chinese_meaning"]))
        else:
            prompt_parts.append(str(item.get("english_text") or ""))
        prompt = "".join(prompt_parts)
        size = _fit_size(prompt, doc.font, 11, doc.content_width * 0.72)
        pdf.setFont(doc.font, size)
        pdf.drawString(PAGE_MARGIN, doc.y, prompt)
        hint_parts = []
        if item.get("part_of_speech"):
            hint_parts.append(str(item["part_of_speech"]))
        if item.get("phonetic"):
            hint_parts.append(f"/{str(item['phonetic']).strip('/')}/")
        hint_parts.append(TYPE_LABELS.get(item.get("item_type"), "英语"))
        hint = "  ".join(hint_parts)
        hint_size = _fit_size(hint, doc.font, 9, doc.content_width * 0.26)
        pdf.setFont(doc.font, hint_size)
        pdf.setFillColorRGB(*MUTED_INK)
        pdf.drawRightString(A4_WIDTH - PAGE_MARGIN, doc.y, hint)
        pdf.setFillColorRGB(0, 0, 0)
        doc.y -= 16

        grid_top = doc.y
        draw_four_line_grid(pdf, PAGE_MARGIN, grid_top, doc.content_width, line_gap=GRID_GAP)
        doc.y = grid_top - GRID_GAP * 3 - 14

    if include_answer_sheet:
        answer_title = f"{doc.grade}英语 · 检测卷参考答案"
        doc.new_page(answer_title)
        for index, item in enumerate(original_items, start=1):
            doc.ensure_space(40)
            doc.text(
                f"{index}. {item.get('english_text') or ''}（{TYPE_LABELS.get(item.get('item_type'), '英语')}）",
                size=11,
                leading=19,
            )
            details = []
            if item.get("phonetic"):
                details.append(f"音标：/{str(item['phonetic']).strip('/')}/")
            if item.get("part_of_speech"):
                details.append(f"词性：{item['part_of_speech']}")
            if item.get("chinese_meaning"):
                details.append(f"释义：{item['chinese_meaning']}")
            if item.get("plural_form"):
                details.append(f"复数：{item['plural_form']}")
            if item.get("past_form"):
                details.append(f"过去式：{item['past_form']}")
            if details:
                doc.text("    ".join(details), size=9.5, leading=16, indent=14, color=MUTED_INK)
            if item.get("example_sentence"):
                doc.text(f"例句：{item['example_sentence']}", size=9.5, leading=16, indent=14, color=MUTED_INK)
            doc.y -= 7
    return doc.finish()


def _render_standard(
    doc: _EnglishDoc,
    items: list[dict],
    include_answer_sheet: bool,
    repetitions: int = 1,
) -> bytes:
    original_items = list(items)
    practice_items = _expand_english_items(items, repetitions)
    doc.exam = False
    doc.title = f"{doc.grade}英语练习"
    doc.new_page()
    for index, item in enumerate(practice_items, start=1):
        item_type = TYPE_LABELS.get(item.get("item_type"), "英语")
        doc.ensure_space(62)
        doc.text(f"{index}.（{item_type}）", size=11, leading=19)
        doc.text(str(item.get("english_text") or ""), size=11, leading=18, indent=14, latin=True)
        if item.get("chinese_meaning"):
            doc.text(f"中文释义：{item['chinese_meaning']}", size=9.5, leading=16, indent=14, color=MUTED_INK)
        doc.y -= 8
        doc.pdf.setStrokeColorRGB(*RULE_INK)
        doc.pdf.setLineWidth(0.6)
        doc.pdf.line(PAGE_MARGIN + 14, doc.y, A4_WIDTH - PAGE_MARGIN, doc.y)
        doc.y -= 16

    if include_answer_sheet:
        doc.new_page(f"{doc.grade}英语练习 · 参考内容")
        for index, item in enumerate(original_items, start=1):
            doc.ensure_space(50)
            doc.text(
                f"{index}. {item.get('english_text') or ''}（{TYPE_LABELS.get(item.get('item_type'), '英语')}）",
                size=11,
                leading=19,
            )
            details = []
            if item.get("phonetic"):
                details.append(f"音标：/{str(item['phonetic']).strip('/')}/")
            if item.get("part_of_speech"):
                details.append(f"词性：{item['part_of_speech']}")
            if item.get("chinese_meaning"):
                details.append(f"中文释义：{item['chinese_meaning']}")
            if item.get("plural_form"):
                details.append(f"复数：{item['plural_form']}")
            if item.get("past_form"):
                details.append(f"过去式：{item['past_form']}")
            if details:
                doc.text("    ".join(details), size=9.5, leading=16, indent=14, color=MUTED_INK)
            if item.get("example_sentence"):
                doc.text(f"例句：{item['example_sentence']}", size=9.5, leading=16, indent=14, color=MUTED_INK)
            doc.y -= 7
    return doc.finish()


def render_english_pdf(
    items: list[dict],
    grade: str,
    include_answer_sheet: bool = True,
    template_mode: str | None = None,
    repetitions: int = 1,
) -> bytes:
    mode = template_mode if template_mode in ENGLISH_TEMPLATE_MODES else None
    if mode is None:
        mode = _auto_mode(items)
    doc = _EnglishDoc(grade)
    if mode == "four_line":
        return _render_four_line(doc, items, include_answer_sheet, repetitions)
    if mode == "exam":
        return _render_exam(doc, items, include_answer_sheet, repetitions)
    return _render_standard(doc, items, include_answer_sheet, repetitions)
