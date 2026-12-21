"""Chinese worksheet PDF layouts tailored to domestic primary-school print styles.

Supported layouts:
- ``tianzige``      田字格字帖（一字三描红 / 组词）
- ``pinyin_words``  看拼音写词语（拼音 + 空田字格，答案另页）
- ``poem_exam``     古诗文积累与运用试卷（默写填空 + 字词释义 + 译文）
- ``article_sheet`` 课文积累与默写单
- ``standard``      兼容旧版通用版式
"""

from io import BytesIO
import math
import re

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
    TIANZIGE_INK,
    TRACE_INK,
    draw_dashed_rule,
    draw_tianzige,
    draw_tianzige_row,
    register_latin_font,
    wrap_text,
)
from app.services.pdf_service import _register_font


TYPE_LABELS = {
    "character": "生字",
    "word": "词语",
    "poem": "古诗文",
    "article": "课文",
    "dictation": "听写",
}
CATEGORY_LABELS = {
    "category_1": "一类字",
    "category_2": "二类字",
    "一类字": "一类字",
    "二类字": "二类字",
}
CHINESE_TEMPLATE_MODES = {"tianzige", "pinyin_words", "poem_exam", "article_sheet", "standard"}

_ANNOTATION_NOTE_RE = re.compile(r"([^：:，,。；;\s]{1,10})[：:]([^；;。]+)")


def _auto_mode(items: list[dict]) -> str:
    types = {item.get("item_type") for item in items}
    if not types:
        return "standard"
    if types == {"poem"}:
        return "poem_exam"
    if types <= {"character"}:
        return "tianzige"
    if types <= {"character", "word", "dictation"}:
        return "tianzige" if "character" in types else "pinyin_words"
    if types == {"article"}:
        return "article_sheet"
    return "standard"


WORD_STUDY_TYPES = {"character", "word", "dictation"}


def _expand_word_study_items(items: list[dict], repetitions: int) -> list[dict]:
    """Repeat each character/word/dictation item for the chosen 遍数."""
    times = max(1, min(10, int(repetitions or 1)))
    if times == 1:
        return list(items)
    expanded: list[dict] = []
    for item in items:
        if item.get("item_type") in WORD_STUDY_TYPES:
            expanded.extend([item] * times)
        else:
            expanded.append(item)
    return expanded


def _fit_font(text: str, font_name: str, preferred: float, max_width: float, minimum: float = 6.0) -> float:
    size = preferred
    while size > minimum and stringWidth(text, font_name, size) > max_width:
        size -= 0.5
    return max(size, minimum)


def _annotation_parts(item: dict) -> dict:
    """Split stored annotation into author / notes / translation segments."""
    raw = str(item.get("annotation") or "").replace("\r", "")
    author = ""
    notes_parts: list[str] = []
    translation_parts: list[str] = []
    for line in raw.split("\n"):
        line = line.strip()
        if not line:
            continue
        if line.startswith("注释："):
            notes_parts.append(line[len("注释："):].strip())
        elif line.startswith("译文：") or line.startswith("诗意："):
            translation_parts.append(re.split(r"[：:]", line, maxsplit=1)[1].strip())
        elif line.startswith("（") or (not author and len(line) <= 30 and "：" not in line and "。" not in line):
            author = line
        elif "注释：" in line:
            notes_parts.append(line.split("注释：", 1)[1].strip())
        elif "译文：" in line:
            translation_parts.append(line.split("译文：", 1)[1].strip())
    if not notes_parts and raw and not translation_parts:
        # The whole annotation may itself be notes without a prefix.
        notes_parts.append(raw.replace("\n", "；"))
    notes = "；".join(part for part in notes_parts if part)
    translation = "；".join(part for part in translation_parts if part)
    terms: list[tuple[str, str]] = []
    for key, value in _ANNOTATION_NOTE_RE.findall(notes):
        key = key.strip("，,；;。 ")
        value = value.strip("，,；;。 ")
        if key and value and (key, value) not in terms:
            terms.append((key, value))
    return {"author": author, "notes": notes, "translation": translation, "terms": terms}


class _ChineseDoc:
    def __init__(self, grade: str, title: str, exam: bool = False):
        self.grade = grade
        self.font = _register_font()
        self.latin = register_latin_font(self.font)
        self.buffer = BytesIO()
        self.pdf = canvas.Canvas(self.buffer, pagesize=A4)
        self.title = title
        self.current_title = title
        self.exam = exam
        self.page_number = 0
        self.started = False
        self.y = A4_HEIGHT - PAGE_MARGIN
        self.content_width = A4_WIDTH - 2 * PAGE_MARGIN
        self.total_pages: int | None = None
        self.footer_left: str | None = None
        self.custom_info_line: str | None = None
        self.hide_info: bool = False

    # ----- page furniture -------------------------------------------------
    def draw_header(self, title: str) -> None:
        pdf = self.pdf
        pdf.setFillColorRGB(0, 0, 0)
        pdf.setFont(self.font, 16)
        pdf.drawCentredString(A4_WIDTH / 2, A4_HEIGHT - PAGE_MARGIN - 4, title)
        pdf.setFont(self.font, 9.5)
        if self.exam:
            info_left = f"年级：{self.grade}"
            info_mid = "班级：____________    姓名：____________    学号：____________"
            pdf.drawString(PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 26, info_left)
            pdf.drawCentredString(A4_WIDTH / 2 + 40, A4_HEIGHT - PAGE_MARGIN - 26, info_mid)
            pdf.setStrokeColorRGB(0.25, 0.25, 0.25)
            pdf.setLineWidth(0.8)
            pdf.line(PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 34, A4_WIDTH - PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 34)
            self.y = A4_HEIGHT - PAGE_MARGIN - 52
        else:
            if self.hide_info:
                self.y = A4_HEIGHT - PAGE_MARGIN - 36
                return
            if self.custom_info_line:
                pdf.setFont(self.font, 10)
                pdf.drawCentredString(A4_WIDTH / 2, A4_HEIGHT - PAGE_MARGIN - 26, self.custom_info_line)
            else:
                pdf.drawString(PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 26, f"年级：{self.grade}")
                pdf.drawCentredString(
                    A4_WIDTH / 2,
                    A4_HEIGHT - PAGE_MARGIN - 26,
                    "姓名：____________    日期：____________",
                )
            pdf.setStrokeColorRGB(*RULE_INK)
            pdf.setLineWidth(0.6)
            pdf.line(PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 34, A4_WIDTH - PAGE_MARGIN, A4_HEIGHT - PAGE_MARGIN - 34)
            self.y = A4_HEIGHT - PAGE_MARGIN - 50

    def footer(self) -> None:
        pdf = self.pdf
        pdf.setFont(self.font, 9)
        pdf.setFillColorRGB(*MUTED_INK)
        if self.footer_left:
            pdf.drawString(PAGE_MARGIN, 22, self.footer_left)
        if self.total_pages:
            pdf.drawRightString(A4_WIDTH - PAGE_MARGIN, 22, f"共 {self.total_pages} 页，第 {self.page_number} 页")
        else:
            pdf.drawRightString(A4_WIDTH - PAGE_MARGIN, 20, f"第 {self.page_number} 页")
        pdf.setFillColorRGB(0, 0, 0)

    def new_page(self, title: str | None = None) -> None:
        if self.started:
            self.footer()
            self.pdf.showPage()
        self.page_number = 1 if not self.started else self.page_number + 1
        self.started = True
        if title is not None:
            self.title = title
        self.current_title = self.title
        self.draw_header(self.title)

    def ensure_space(self, height: float, title: str | None = None) -> None:
        if self.y - height < PAGE_MARGIN + 22:
            self.new_page(title)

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


# ---------------------------------------------------------------------------
# 田字格字帖
# ---------------------------------------------------------------------------
def _draw_answer_text(doc: _ChineseDoc, items: list[dict], title: str, *, start_new_page: bool = True) -> None:
    if start_new_page:
        doc.new_page(title)
    else:
        doc.ensure_space(36)
    for index, item in enumerate(items, start=1):
        item_title = item.get("title") or item.get("lesson_name") or item.get("content") or TYPE_LABELS.get(item.get("item_type"), "语文")
        label = TYPE_LABELS.get(item.get("item_type"), "语文")
        doc.ensure_space(28)
        doc.text(f"{index}. {item_title}（{label}）", size=11, leading=19)
        if item.get("pinyin"):
            doc.ensure_space(16)
            label = "拼音："
            doc.pdf.setFillColorRGB(*MUTED_INK)
            doc.pdf.setFont(doc.font, 9.5)
            doc.pdf.drawString(PAGE_MARGIN + 14, doc.y, label)
            doc.pdf.setFont(doc.latin, 9.5)
            doc.pdf.drawString(PAGE_MARGIN + 14 + stringWidth(label, doc.font, 9.5), doc.y, str(item["pinyin"]))
            doc.pdf.setFillColorRGB(0, 0, 0)
            doc.y -= 16
        if item.get("character_category"):
            doc.text(
                f"类别：{CATEGORY_LABELS.get(item['character_category'], item['character_category'])}",
                size=9.5,
                leading=16,
                indent=14,
                color=MUTED_INK,
            )
        profile_bits = []
        if item.get("radical"):
            profile_bits.append(f"部首：{item['radical']}")
        if item.get("stroke_count"):
            profile_bits.append(f"笔画：{item['stroke_count']}")
        if item.get("structure"):
            profile_bits.append(f"结构：{item['structure']}")
        if profile_bits:
            doc.text("；".join(profile_bits), size=9.5, leading=16, indent=14, color=MUTED_INK)
        if item.get("content") and str(item["content"]) != str(item_title):
            doc.text(str(item["content"]), size=11, leading=18, indent=14)
        if item.get("annotation"):
            doc.text(f"注释：{item['annotation']}", size=9.5, leading=16, indent=14, color=MUTED_INK)
        words = item.get("words_json")
        if isinstance(words, list) and words:
            doc.text(f"组词：{'、'.join(str(word) for word in words)}", size=9.5, leading=16, indent=14, color=MUTED_INK)
        doc.y -= 7


def _pinyin_tokens(pinyin: str, chars: str) -> list[str]:
    """Return one pinyin token per character, falling back to pypinyin."""
    tokens = [token for token in str(pinyin or "").split() if token]
    if len(tokens) == len(chars):
        return tokens
    try:
        from pypinyin import lazy_pinyin
        generated = lazy_pinyin(chars)
        if len(generated) == len(chars):
            return generated
    except Exception:
        pass
    if len(tokens) == 1 and len(chars) == 1:
        return tokens
    return [tokens[index] if index < len(tokens) else "" for index in range(len(chars))]


def _draw_model_char(pdf, x_center: float, baseline: float, char: str, font: str, size: float, ink: tuple[float, float, float]) -> None:
    pdf.setFillColorRGB(*ink)
    pdf.setFont(font, size)
    pdf.drawCentredString(x_center, baseline, char)
    pdf.setFillColorRGB(0, 0, 0)


def _draw_cell_rect(
    pdf,
    x: float,
    y_top: float,
    width: float,
    height: float,
    char: str | None = None,
    *,
    fill_mode: str = "blank",
    font_name: str | None = None,
) -> None:
    """Draw a rectangular 田字格 cell with a dashed cross."""
    pdf.saveState()
    pdf.setLineWidth(0.55)
    pdf.setStrokeColorRGB(*TIANZIGE_INK)
    pdf.rect(x, y_top - height, width, height, stroke=1, fill=0)
    pdf.setLineWidth(0.35)
    pdf.setDash(1.6, 1.6)
    pdf.line(x + width / 2, y_top, x + width / 2, y_top - height)
    pdf.line(x, y_top - height / 2, x + width, y_top - height / 2)
    pdf.setDash()
    if char and font_name and fill_mode in ("model", "trace"):
        font_size = min(width, height) * 0.72
        pdf.setFillColorRGB(*(MODEL_INK if fill_mode == "model" else TRACE_INK))
        pdf.setFont(font_name, font_size)
        pdf.drawCentredString(x + width / 2, y_top - height / 2 - font_size * 0.36, char)
        pdf.setFillColorRGB(0, 0, 0)
    pdf.restoreState()


def _draw_tianzige_row(
    doc: _ChineseDoc,
    item: dict,
    y_top: float,
    row_height: float,
    right_x: float,
    right_width: float,
    table_right: float,
    model_width: float,
    columns: int,
    cell_width: float,
) -> None:
    pdf = doc.pdf
    y_bottom = y_top - row_height
    pdf.setStrokeColorRGB(*RULE_INK)
    pdf.setLineWidth(0.6)
    pdf.rect(PAGE_MARGIN, y_bottom, table_right - PAGE_MARGIN, row_height, stroke=1, fill=0)
    pdf.line(right_x, y_top, right_x, y_bottom)

    band1_h = row_height * 0.20
    band2_h = row_height * 0.24
    band3_h = (row_height - band1_h - band2_h) * 0.50
    y1 = y_top - band1_h
    y2 = y1 - band2_h
    y3 = y2 - band3_h
    for y_line, x_start in ((y1, right_x), (y2, right_x), (y3, right_x)):
        pdf.line(x_start, y_line, table_right, y_line)

    item_type = item.get("item_type")
    content = str(item.get("content") or item.get("title") or "").strip()
    pinyin = str(item.get("pinyin") or "").strip()

    if item_type == "character":
        char = content[:1] or "字"
        # 左侧大例字：虚线十字 + 大字
        pdf.saveState()
        pdf.setLineWidth(0.4)
        pdf.setDash(1.8, 1.8)
        pdf.setStrokeColorRGB(*TIANZIGE_INK)
        model_mid_x = PAGE_MARGIN + model_width / 2
        model_mid_y = y_bottom + row_height / 2
        pdf.line(model_mid_x, y_top, model_mid_x, y_bottom)
        pdf.line(PAGE_MARGIN, model_mid_y, right_x, model_mid_y)
        pdf.restoreState()
        model_size = min(model_width * 0.78, row_height * 0.70)
        _draw_model_char(pdf, model_mid_x, model_mid_y - model_size * 0.36, char, doc.font, model_size, MODEL_INK)

        info_bits = []
        category = CATEGORY_LABELS.get(item.get("character_category"), "")
        if category:
            info_bits.append(category)
        if item.get("stroke_count"):
            info_bits.append(f"{item['stroke_count']}画")
        if item.get("radical"):
            info_bits.append(f"部首：{item['radical']}")
        if item.get("structure"):
            info_bits.append(str(item["structure"]))
        info = "    ".join(info_bits)
        if info:
            info_size = _fit_font(info, doc.font, 9.5, right_width - 14)
            pdf.setFont(doc.font, info_size)
            pdf.setFillColorRGB(*MUTED_INK)
            pdf.drawString(right_x + 8, y1 + (band1_h - info_size) / 2 + 1, info)
            pdf.setFillColorRGB(0, 0, 0)

        if pinyin:
            pinyin_size = _fit_font(pinyin, doc.latin, 12, right_width * 0.55)
            pdf.setFont(doc.latin, pinyin_size)
            pdf.setFillColorRGB(*MODEL_INK)
            pdf.drawCentredString(right_x + right_width * 0.28, y2 + (band2_h - pinyin_size) / 2 + 1, pinyin)
            pdf.setFillColorRGB(0, 0, 0)

        words = item.get("words_json")
        if isinstance(words, list) and words:
            word_text = "  ".join(str(word) for word in words)
            word_size = _fit_font(word_text, doc.font, 10.5, right_width * 0.40)
            pdf.setFont(doc.font, word_size)
            pdf.drawRightString(table_right - 10, y2 + (band2_h - word_size) / 2 + 1, word_text)

        # 描红行：前 3 格描红，其余留白
        for col in range(columns):
            mode = "trace" if col < 3 else "blank"
            _draw_cell_rect(
                pdf,
                right_x + col * cell_width,
                y2,
                cell_width,
                band3_h,
                char if col < 3 else None,
                fill_mode=mode,
                font_name=doc.font,
            )
        # 独立书写行：全部留白
        for col in range(columns):
            _draw_cell_rect(pdf, right_x + col * cell_width, y3, cell_width, row_height - band1_h - band2_h - band3_h)
    else:
        chars = [char for char in content if not char.isspace()] or ["词"]
        visible_chars = chars[:4]
        label = TYPE_LABELS.get(item_type, "词语")
        header = f"{content}（{label}）"
        header_size = _fit_font(header, doc.font, 10, right_width - 14)
        pdf.setFont(doc.font, header_size)
        pdf.setFillColorRGB(*MUTED_INK)
        pdf.drawString(right_x + 8, y1 + (band1_h - header_size) / 2 + 1, header)
        pdf.setFillColorRGB(0, 0, 0)
        tokens = _pinyin_tokens(pinyin, "".join(visible_chars))
        pinyin_text = " ".join(token for token in tokens if token)
        if pinyin_text:
            pinyin_size = _fit_font(pinyin_text, doc.latin, 11, right_width - 16)
            pdf.setFont(doc.latin, pinyin_size)
            pdf.drawString(right_x + 8, y2 + (band2_h - pinyin_size) / 2 + 1, pinyin_text)
        for col in range(columns):
            if col < len(visible_chars):
                mode = "model" if col < 2 else "trace"
                _draw_cell_rect(
                    pdf,
                    right_x + col * cell_width,
                    y2,
                    cell_width,
                    band3_h,
                    visible_chars[col],
                    fill_mode=mode,
                    font_name=doc.font,
                )
            else:
                _draw_cell_rect(pdf, right_x + col * cell_width, y2, cell_width, band3_h)
        for col in range(columns):
            _draw_cell_rect(pdf, right_x + col * cell_width, y3, cell_width, row_height - band1_h - band2_h - band3_h)


def draw_chinese_character_row(doc: _ChineseDoc, item: dict, y_top: float, row_height: float) -> None:
    """Draw one flowing tianzige character row at ``y_top`` (used by assembly)."""
    model_width = min(78.0, max(56.0, row_height * 0.92))
    right_x = PAGE_MARGIN + model_width
    right_width = A4_WIDTH - PAGE_MARGIN - right_x
    table_right = A4_WIDTH - PAGE_MARGIN
    columns = 10
    cell_width = right_width / columns
    _draw_tianzige_row(
        doc,
        item,
        y_top,
        row_height,
        right_x,
        right_width,
        table_right,
        model_width,
        columns,
        cell_width,
    )


def _render_tianzige(
    doc: _ChineseDoc,
    items: list[dict],
    include_answer_sheet: bool,
    repetitions: int = 1,
) -> bytes:
    """人教写字表风格字帖：每页 8 行表格。

    每行左侧为大例字田字格（跨满整行），右侧从上到下为：
    笔画/部首/结构信息行、拼音与组词行、描红与空白书写格行。
    """
    original_items = list(items)
    practice_items = _expand_word_study_items(items, repetitions)
    doc.exam = False
    doc.title = f"{doc.grade}语文 · 田字格字帖"
    doc.custom_info_line = "年级：____年____班    姓名：____________    ____年__月__日"
    doc.footer_left = "书写：☆☆☆☆☆    坐姿：☆☆☆☆☆    握笔：☆☆☆☆☆"
    practice_pages = max(1, math.ceil(len(practice_items) / 8)) if practice_items else 1
    answer_pages = max(1, math.ceil(len(original_items) / 10)) if include_answer_sheet else 0
    doc.total_pages = practice_pages + answer_pages
    doc.new_page(doc.title)

    pdf = doc.pdf
    rows_top = doc.y + 2
    row_height = (rows_top - (PAGE_MARGIN + 30)) / 8
    model_width = min(78.0, max(56.0, row_height * 0.92))
    right_x = PAGE_MARGIN + model_width
    right_width = A4_WIDTH - PAGE_MARGIN - right_x
    table_right = A4_WIDTH - PAGE_MARGIN
    columns = 10
    cell_width = right_width / columns

    for index, item in enumerate(practice_items):
        slot = index % 8
        if index > 0 and slot == 0:
            doc.new_page(doc.title)
        y_top = rows_top - slot * row_height
        _draw_tianzige_row(
            doc,
            item,
            rows_top - slot * row_height,
            row_height,
            right_x,
            right_width,
            table_right,
            model_width,
            columns,
            cell_width,
        )
    if include_answer_sheet:
        _draw_answer_text(doc, original_items, f"{doc.grade}语文 · 字帖参考与组词")
    return doc.finish()


# ---------------------------------------------------------------------------
# 看拼音写词语
# ---------------------------------------------------------------------------
def draw_chinese_word_cell(
    doc: _ChineseDoc,
    item: dict,
    center_x: float,
    y_top: float,
    col_width: float,
    row_height: float,
    answer: bool = False,
) -> None:
    pdf = doc.pdf
    word = str(item.get("content") or item.get("title") or "").strip()
    chars = "".join(char for char in word if not char.isspace())[:4] or "词"
    pinyin = str(item.get("pinyin") or "").strip()
    tokens = _pinyin_tokens(pinyin, chars)
    cell_size = min(37.0, (col_width - 12) / len(chars), row_height - 22)
    cell_size = max(20.0, cell_size)
    total_width = len(chars) * cell_size
    start_x = center_x - total_width / 2
    cells_top = y_top - 18
    # 共享外框，紧邻田字格共用竖线
    pdf.setStrokeColorRGB(*TIANZIGE_INK)
    pdf.setLineWidth(0.6)
    pdf.rect(start_x, cells_top - cell_size, total_width, cell_size, stroke=1, fill=0)
    pdf.setLineWidth(0.35)
    pdf.setDash(1.6, 1.6)
    for char_index in range(len(chars)):
        cx = start_x + char_index * cell_size
        if char_index > 0:
            pdf.setDash()
            pdf.setLineWidth(0.6)
            pdf.line(cx, cells_top, cx, cells_top - cell_size)
            pdf.setLineWidth(0.35)
            pdf.setDash(1.6, 1.6)
        pdf.line(cx + cell_size / 2, cells_top, cx + cell_size / 2, cells_top - cell_size)
        pdf.line(cx, cells_top - cell_size / 2, cx + cell_size, cells_top - cell_size / 2)
    pdf.setDash()
    for char_index, char in enumerate(chars):
        cx = start_x + char_index * cell_size
        token = tokens[char_index] if char_index < len(tokens) else ""
        if token:
            size = _fit_font(token, doc.latin, 11.5, cell_size + 2)
            pdf.setFont(doc.latin, size)
            pdf.setFillColorRGB(0.1, 0.1, 0.1)
            pdf.drawCentredString(cx + cell_size / 2, y_top - 13, token)
            pdf.setFillColorRGB(0, 0, 0)
        if answer:
            font_size = cell_size * 0.72
            pdf.setFillColorRGB(*MODEL_INK)
            pdf.setFont(doc.font, font_size)
            pdf.drawCentredString(
                cx + cell_size / 2,
                cells_top - cell_size / 2 - font_size * 0.36,
                char,
            )
            pdf.setFillColorRGB(0, 0, 0)


def _draw_pinyin_grid(doc: _ChineseDoc, items: list[dict], *, answer: bool) -> None:
    cols, rows = 6, 11
    col_width = doc.content_width / cols
    rows_top = doc.y - 6
    row_height = (rows_top - (PAGE_MARGIN + 26)) / rows
    per_page = cols * rows
    pdf = doc.pdf
    for index, item in enumerate(items):
        slot = index % per_page
        if index > 0 and slot == 0:
            doc.new_page(doc.title)
        row = slot // cols
        col = slot % cols
        center_x = PAGE_MARGIN + col * col_width + col_width / 2
        y_top = rows_top - row * row_height
        draw_chinese_word_cell(
            doc,
            item,
            center_x,
            y_top,
            col_width,
            row_height,
            answer=answer,
        )

def _render_pinyin_words(
    doc: _ChineseDoc,
    items: list[dict],
    include_answer_sheet: bool,
    repetitions: int = 1,
) -> bytes:
    original_items = list(items)
    practice_items = _expand_word_study_items(items, repetitions)
    doc.exam = False
    doc.hide_info = True
    doc.title = f"{doc.grade}语文 · 看拼音写词语"
    practice_pages = max(1, math.ceil(len(practice_items) / 66)) if practice_items else 1
    answer_pages = max(1, math.ceil(len(original_items) / 66)) if include_answer_sheet else 0
    doc.total_pages = practice_pages + answer_pages
    doc.new_page(doc.title)
    _draw_pinyin_grid(doc, practice_items, answer=False)

    if include_answer_sheet:
        doc.title = f"{doc.grade}语文 · 看拼音写词语参考答案"
        doc.new_page(doc.title)
        _draw_pinyin_grid(doc, original_items, answer=True)
    return doc.finish()


# ---------------------------------------------------------------------------
# 古诗文试卷
# ---------------------------------------------------------------------------
def draw_chinese_poem_body(doc: _ChineseDoc, items: list[dict], *, embedded: bool = False) -> None:
    if not embedded:
        doc.text("一、默写填空：把下面的诗句补充完整。", size=11, leading=20)
        doc.y -= 4
    second_section_started = False

    for index, item in enumerate(items, start=1):
        title = str(item.get("title") or "古诗").strip()
        raw_lines = [line.strip() for line in str(item.get("content") or "").splitlines() if line.strip()]
        if not raw_lines:
            raw_lines = [str(item.get("content") or "").strip()]
        parts = _annotation_parts(item)
        author_line = parts["author"]
        poem_height = 26 + len(raw_lines) * 21
        doc.ensure_space(poem_height + 30)

        doc.pdf.setFont(doc.font, 11.5)
        heading = f"{index}. 《{title}》"
        doc.pdf.drawString(PAGE_MARGIN, doc.y, heading)
        if author_line:
            offset = stringWidth(heading, doc.font, 11.5) + 8
            doc.pdf.setFont(doc.font, 10)
            doc.pdf.setFillColorRGB(*MUTED_INK)
            doc.pdf.drawString(PAGE_MARGIN + offset, doc.y, author_line)
            doc.pdf.setFillColorRGB(0, 0, 0)
        doc.y -= 21

        shown_count = max(1, len(raw_lines) // 2)
        for line_index, line in enumerate(raw_lines):
            doc.ensure_space(22)
            if line_index < shown_count:
                doc.pdf.setFont(doc.font, 11)
                doc.pdf.drawString(PAGE_MARGIN + 20, doc.y, line)
            else:
                draw_dashed_rule(doc.pdf, PAGE_MARGIN + 20, doc.y - 2, A4_WIDTH - PAGE_MARGIN - 20, ink=(0.55, 0.55, 0.55))
                doc.pdf.setFont(doc.font, 8.5)
                doc.pdf.setFillColorRGB(*MUTED_INK)
                doc.pdf.drawRightString(A4_WIDTH - PAGE_MARGIN - 20, doc.y - 11, "请在此处默写")
                doc.pdf.setFillColorRGB(0, 0, 0)
            doc.y -= 23

        if parts["terms"] or parts["translation"]:
            if not second_section_started:
                doc.y -= 8
                doc.ensure_space(28)
                if embedded:
                    doc.text("字词释义与句子翻译：", size=10.5, leading=18)
                else:
                    doc.text("二、字词释义与句子翻译。", size=11, leading=20)
                second_section_started = True
            if parts["terms"]:
                doc.y -= 2
                term_prompts = [f"“{key}”：______________" for key, _ in parts["terms"]]
                joined = "    ".join(term_prompts)
                doc.text(joined, size=10, leading=20, indent=4)
            if parts["translation"]:
                doc.ensure_space(44)
                doc.text(f"用自己的话说说《{title}》的意思：", size=10, leading=18, indent=4)
                for _ in range(2):
                    doc.ensure_space(20)
                    draw_dashed_rule(doc.pdf, PAGE_MARGIN + 14, doc.y - 2, A4_WIDTH - PAGE_MARGIN, ink=(0.62, 0.62, 0.62))
                    doc.y -= 21
        doc.y -= 12


def draw_chinese_poem_answers(doc: _ChineseDoc, items: list[dict]) -> None:
    for index, item in enumerate(items, start=1):
        title = str(item.get("title") or "古诗")
        parts = _annotation_parts(item)
        doc.ensure_space(30)
        heading = f"{index}. 《{title}》"
        if parts["author"]:
            heading += f"  {parts['author']}"
        doc.text(heading, size=11, leading=19)
        for line in [line.strip() for line in str(item.get("content") or "").splitlines() if line.strip()]:
            doc.text(line, size=10.5, leading=18, indent=14)
        if parts["notes"]:
            doc.text(f"注释：{parts['notes']}", size=9.5, leading=16, indent=14, color=MUTED_INK)
        if parts["translation"]:
            doc.text(f"译文：{parts['translation']}", size=9.5, leading=16, indent=14, color=MUTED_INK)
        doc.y -= 8


def _render_poem_exam(doc: _ChineseDoc, items: list[dict], include_answer_sheet: bool) -> bytes:
    doc.exam = True
    doc.title = f"{doc.grade}语文 · 古诗文积累与运用"
    doc.new_page(doc.title)
    draw_chinese_poem_body(doc, items)
    if include_answer_sheet:
        doc.new_page(f"{doc.grade}语文 · 古诗文参考答案")
        draw_chinese_poem_answers(doc, items)
    return doc.finish()


# ---------------------------------------------------------------------------
# 课文积累单
# ---------------------------------------------------------------------------
def draw_chinese_article_body(doc: _ChineseDoc, items: list[dict]) -> None:
    for index, item in enumerate(items, start=1):
        title = str(item.get("title") or "课文").strip()
        raw = str(item.get("annotation") or "")
        key_words: list[str] = []
        objectives = ""
        for line in raw.splitlines():
            line = line.strip()
            if line.startswith("重点词语："):
                key_words = [word.strip() for word in re.split(r"[、，,；;\s]+", line[len("重点词语："):]) if word.strip()]
            elif line.startswith("学习目标："):
                objectives = line[len("学习目标："):].strip()
        doc.ensure_space(120)
        doc.text(f"{index}. {title}", size=12, leading=21)
        if key_words:
            doc.text(f"重点词语：{'、'.join(key_words)}", size=10, leading=18, indent=12)
            chars: list[str] = []
            for word in key_words:
                chars.extend(list(word))
            cell_size = 25.0
            per_row = int(doc.content_width // (cell_size + 2))
            offset = 0
            while offset < len(chars):
                chunk = chars[offset:offset + per_row]
                doc.ensure_space(cell_size + 10)
                draw_tianzige_row(doc.pdf, PAGE_MARGIN + 12, doc.y, cell_size, len(chunk), chars="".join(chunk), font_name=doc.font)
                doc.y -= cell_size + 10
                offset += per_row
            doc.y -= 4
        doc.text("课文内容默写 / 要点回顾：", size=10.5, leading=18, indent=12)
        for _ in range(2):
            doc.ensure_space(22)
            draw_dashed_rule(doc.pdf, PAGE_MARGIN + 14, doc.y - 2, A4_WIDTH - PAGE_MARGIN, ink=(0.62, 0.62, 0.62))
            doc.y -= 22
        if objectives:
            doc.text(f"学习目标：{objectives}", size=9.5, leading=16, indent=12, color=MUTED_INK)
        doc.y -= 12


def draw_chinese_article_answers(doc: _ChineseDoc, items: list[dict]) -> None:
    for index, item in enumerate(items, start=1):
        title = str(item.get("title") or "课文").strip()
        doc.ensure_space(30)
        doc.text(f"{index}. {title}", size=11, leading=19)
        if item.get("content"):
            doc.text(str(item["content"]), size=10.5, leading=18, indent=14)
        if item.get("annotation"):
            doc.text(str(item["annotation"]), size=9.5, leading=16, indent=14, color=MUTED_INK)
        doc.y -= 8


def draw_chinese_word_answers(doc: _ChineseDoc, items: list[dict]) -> None:
    """Compact flowing answers for 看拼音写词语 / 听写 sections."""
    for index, item in enumerate(items, start=1):
        doc.ensure_space(26)
        word = str(item.get("content") or item.get("title") or "").strip()
        label = TYPE_LABELS.get(item.get("item_type"), "词语")
        pinyin = str(item.get("pinyin") or "").strip()
        line = f"{index}. {word}（{label}）"
        if pinyin:
            line += f"    拼音：{pinyin}"
        doc.text(line, size=10.5, leading=19)
        doc.y -= 3


def _render_article_sheet(doc: _ChineseDoc, items: list[dict], include_answer_sheet: bool) -> bytes:
    doc.exam = False
    doc.title = f"{doc.grade}语文 · 课文积累与默写"
    doc.new_page(doc.title)
    draw_chinese_article_body(doc, items)
    if include_answer_sheet:
        doc.new_page(f"{doc.grade}语文 · 课文积累参考")
        draw_chinese_article_answers(doc, items)
    return doc.finish()


# ---------------------------------------------------------------------------
# 通用版式（兼容旧版行为）
# ---------------------------------------------------------------------------
def _render_standard(
    doc: _ChineseDoc,
    items: list[dict],
    include_answer_sheet: bool,
    repetitions: int = 1,
) -> bytes:
    original_items = list(items)
    practice_items = _expand_word_study_items(items, repetitions)
    doc.exam = False
    doc.title = f"{doc.grade}语文练习"
    doc.new_page(doc.title)
    for index, item in enumerate(practice_items, start=1):
        item_title = item.get("title") or item.get("lesson_name") or TYPE_LABELS.get(item.get("item_type"), "语文")
        label = TYPE_LABELS.get(item.get("item_type"), "语文")
        doc.text(f"{index}. {item_title}（{label}）", size=11, leading=19)
        doc.ensure_space(38)
        doc.text("默写 / 抄写：", size=10, leading=18, indent=14)
        blank_lines = 2 if item.get("item_type") in ("poem", "article") else 1
        for _ in range(blank_lines):
            doc.ensure_space(23)
            draw_dashed_rule(doc.pdf, PAGE_MARGIN + 14, doc.y - 2, A4_WIDTH - PAGE_MARGIN, ink=(0.62, 0.62, 0.62))
            doc.y -= 23
        doc.y -= 7

    if include_answer_sheet:
        _draw_answer_text(doc, original_items, f"{doc.grade}语文练习 · 参考内容")
    return doc.finish()


def render_chinese_pdf(
    items: list[dict],
    grade: str,
    include_answer_sheet: bool = True,
    template_mode: str | None = None,
    repetitions: int = 1,
) -> bytes:
    mode = template_mode if template_mode in CHINESE_TEMPLATE_MODES else None
    if mode is None:
        mode = _auto_mode(items)
    doc = _ChineseDoc(grade, f"{grade}语文练习")
    if mode == "tianzige":
        return _render_tianzige(doc, items, include_answer_sheet, repetitions)
    if mode == "pinyin_words":
        return _render_pinyin_words(doc, items, include_answer_sheet, repetitions)
    if mode == "poem_exam":
        return _render_poem_exam(doc, items, include_answer_sheet)
    if mode == "article_sheet":
        return _render_article_sheet(doc, items, include_answer_sheet)
    return _render_standard(doc, items, include_answer_sheet, repetitions)
