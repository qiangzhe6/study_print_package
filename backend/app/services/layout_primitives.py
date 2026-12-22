"""Shared A4 layout primitives for domestic primary-school worksheet styles.

All coordinates are ReportLab points measured from the bottom-left corner.
Callers pass the top edge (``y_top``) for grid helpers so layouts can flow
top-to-bottom while grids draw downward.
"""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont

A4_WIDTH, A4_HEIGHT = A4
PAGE_MARGIN = 42
LATIN_FONT_NAME = "LayoutLatin"

# Soft print-friendly ink colours (black-white printers render them as light grey).
TIANZIGE_INK = (0.84, 0.45, 0.45)
FOUR_LINE_INK = (0.42, 0.62, 0.82)
MODEL_INK = (0.08, 0.08, 0.08)
TRACE_INK = (0.72, 0.72, 0.72)
MUTED_INK = (0.42, 0.42, 0.42)
RULE_INK = (0.78, 0.78, 0.78)

_LATIN_FONT_PATH = Path(r"C:\Windows\Fonts\arial.ttf")


def register_latin_font(fallback: str) -> str:
    """Register Arial (or another Latin font) so pinyin tone marks render."""
    if LATIN_FONT_NAME in pdfmetrics.getRegisteredFontNames():
        return LATIN_FONT_NAME
    if _LATIN_FONT_PATH.exists():
        try:
            pdfmetrics.registerFont(TTFont(LATIN_FONT_NAME, str(_LATIN_FONT_PATH)))
            return LATIN_FONT_NAME
        except Exception:
            return fallback
    return fallback


def wrap_text(text: str, font_name: str, font_size: float, max_width: float) -> list[str]:
    lines: list[str] = []
    for paragraph in str(text or "").split("\n"):
        if not paragraph:
            lines.append("")
            continue
        line = ""
        for character in paragraph:
            candidate = line + character
            if line and stringWidth(candidate, font_name, font_size) > max_width:
                lines.append(line)
                line = character
            else:
                line = candidate
        lines.append(line)
    return lines or [""]


def wrap_latin_text(text: str, font_name: str, font_size: float, max_width: float) -> list[str]:
    """Word-aware wrapping for English text so words are not split mid-word."""
    lines: list[str] = []
    for paragraph in str(text or "").split("\n"):
        if not paragraph:
            lines.append("")
            continue
        line = ""
        for word in paragraph.split(" "):
            candidate = word if not line else f"{line} {word}"
            if line and stringWidth(candidate, font_name, font_size) > max_width:
                lines.append(line)
                line = word
            else:
                line = candidate
            while len(line) > 1 and stringWidth(line, font_name, font_size) > max_width:
                cut = len(line) - 1
                while cut > 1 and stringWidth(line[:cut], font_name, font_size) > max_width:
                    cut -= 1
                lines.append(line[:cut])
                line = line[cut:]
        lines.append(line)
    return lines or [""]


def draw_tianzige(
    pdf,
    x: float,
    y_top: float,
    size: float,
    char: str | None = None,
    *,
    fill_mode: str = "blank",
    ink: tuple[float, float, float] = TIANZIGE_INK,
    font_name: str | None = None,
) -> None:
    """Draw one 田字格 cell; fill_mode is blank / model / trace."""
    pdf.saveState()
    pdf.setLineWidth(0.55)
    pdf.setStrokeColorRGB(*ink)
    pdf.rect(x, y_top - size, size, size, stroke=1, fill=0)
    pdf.setLineWidth(0.4)
    pdf.setDash(1.6, 1.6)
    pdf.line(x + size / 2, y_top, x + size / 2, y_top - size)
    pdf.line(x, y_top - size / 2, x + size, y_top - size / 2)
    pdf.setDash()
    if char and font_name and fill_mode in ("model", "trace"):
        font_size = size * 0.72
        pdf.setFillColorRGB(*(MODEL_INK if fill_mode == "model" else TRACE_INK))
        pdf.setFont(font_name, font_size)
        pdf.drawCentredString(x + size / 2, y_top - size / 2 - font_size * 0.36, char)
        pdf.setFillColorRGB(0, 0, 0)
    pdf.restoreState()


def draw_tianzige_row(
    pdf,
    x: float,
    y_top: float,
    cell_size: float,
    count: int,
    *,
    chars: str = "",
    modes: list[str] | None = None,
    font_name: str | None = None,
    gap: float = 0.0,
) -> None:
    for index in range(count):
        char = chars[index] if index < len(chars) else None
        mode = (modes[index] if modes and index < len(modes) else "blank") if char else "blank"
        draw_tianzige(
            pdf,
            x + index * (cell_size + gap),
            y_top,
            cell_size,
            char,
            fill_mode=mode,
            font_name=font_name,
        )


def draw_four_line_grid(
    pdf,
    x: float,
    y_top: float,
    width: float,
    *,
    line_gap: float = 9.0,
    ink: tuple[float, float, float] = FOUR_LINE_INK,
    dashed_inner: bool = True,
) -> float:
    """Draw a 四线三格 row; returns total height (3 * line_gap).

    The third line from the top is the writing baseline; model text is drawn
    with :func:`draw_four_line_text` so ascenders/descenders line up naturally.
    """
    total_height = line_gap * 3
    pdf.saveState()
    for index in range(4):
        y = y_top - index * line_gap
        outer = index in (0, 3)
        if dashed_inner and not outer:
            pdf.setDash(2.2, 2.0)
            pdf.setStrokeColorRGB(*(min(1.0, c + 0.14) for c in ink))
            pdf.setLineWidth(0.45)
        else:
            pdf.setDash()
            pdf.setStrokeColorRGB(*ink)
            pdf.setLineWidth(0.7 if outer else 0.55)
        pdf.line(x, y, x + width, y)
    pdf.restoreState()
    return total_height


def draw_four_line_text(
    pdf,
    x: float,
    y_top: float,
    text: str,
    font_name: str,
    font_size: float,
    *,
    line_gap: float = 9.0,
    color: tuple[float, float, float] = MODEL_INK,
) -> None:
    """Draw text sitting on the third line (baseline) of the four-line grid."""
    pdf.saveState()
    pdf.setFillColorRGB(*color)
    pdf.setFont(font_name, font_size)
    pdf.drawString(x, y_top - 2 * line_gap + 0.4, text)
    pdf.setFillColorRGB(0, 0, 0)
    pdf.restoreState()


def draw_section_title(pdf, x: float, y: float, text: str, font_name: str, font_size: int = 12) -> None:
    pdf.setFont(font_name, font_size)
    pdf.drawString(x, y, text)


def draw_dashed_rule(pdf, x1: float, y: float, x2: float, ink: tuple[float, float, float] = RULE_INK) -> None:
    pdf.saveState()
    pdf.setStrokeColorRGB(*ink)
    pdf.setLineWidth(0.6)
    pdf.setDash(2.2, 2.2)
    pdf.line(x1, y, x2, y)
    pdf.restoreState()
