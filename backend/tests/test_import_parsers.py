from io import BytesIO

import openpyxl
import pytest

from app.parsers.parsers import parse_csv_or_tsv, parse_docx, parse_pdf_text, parse_text, parse_xlsx
from app.services.import_service import validate_upload


def make_xlsx(rows: list[tuple]) -> bytes:
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    workbook.close()
    return buffer.getvalue()


def test_parse_csv_trims_headers_skips_blank_rows_and_preserves_line_numbers():
    parsed = parse_csv_or_tsv("items.csv", b" word ,meaning\n apple , fruit \n,\n")

    assert parsed == [{"word": " apple ", "meaning": " fruit ", "row_no": 2}]


def test_parse_tsv_and_text_with_utf8_bom():
    assert parse_csv_or_tsv("items.tsv", "word\tmeaning\napple\t苹果".encode("utf-8-sig")) == [
        {"word": "apple", "meaning": "苹果", "row_no": 2}
    ]
    assert parse_text("items.txt", "第一行\n\n 第二行 ".encode("utf-8-sig")) == [
        {"row_no": 1, "content": "第一行"},
        {"row_no": 2, "content": "第二行"},
    ]


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (b"", "文件缺少表头"),
        (b"word,word\na,b", "表头不能重复"),
        (b"word,,meaning\na,b,c", "表头不能为空"),
        (b"word,meaning\napple", "第 2 行列数与表头不一致"),
        (b'word,meaning\n"unterminated,x', "CSV/TSV 文件格式错误"),
    ],
)
def test_parse_csv_rejects_invalid_structure(content: bytes, message: str):
    with pytest.raises(ValueError, match=message):
        parse_csv_or_tsv("items.csv", content)


def test_parse_xlsx_uses_first_row_as_headers_and_skips_empty_rows():
    content = make_xlsx([(" word ", "meaning"), ("apple", "苹果"), (None, None)])

    assert parse_xlsx("items.xlsx", content) == [
        {"word": "apple", "meaning": "苹果", "row_no": 2}
    ]


def test_parse_xlsx_rejects_corrupt_workbook():
    with pytest.raises(ValueError, match="XLSX 文件无法读取"):
        parse_xlsx("items.xlsx", b"not an xlsx")


def test_parse_docx_paragraphs_and_tables():
    from docx import Document

    document = Document()
    document.add_paragraph("Review this question")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "answer"
    table.cell(0, 1).text = "42"
    buffer = BytesIO()
    document.save(buffer)

    assert parse_docx("lesson.docx", buffer.getvalue()) == [
        {"row_no": 1, "content": "Review this question"},
        {"row_no": 2, "content": "answer | 42"},
    ]


def test_parse_text_pdf():
    from reportlab.pdfgen import canvas

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer)
    pdf.drawString(72, 720, "Read the question")
    pdf.save()

    assert parse_pdf_text("lesson.pdf", buffer.getvalue()) == [
        {"row_no": 1, "content": "Read the question"}
    ]


def test_validate_upload_rejects_invalid_content_and_encoding():
    with pytest.raises(ValueError, match="FILE_CONTENT_INVALID"):
        validate_upload("items.xlsx", "application/octet-stream", b"fake")
    with pytest.raises(ValueError, match="FILE_ENCODING_INVALID"):
        validate_upload("items.csv", "text/csv", b"\xff")
    with pytest.raises(ValueError, match="FILE_CONTENT_INVALID"):
        validate_upload("lesson.docx", "application/octet-stream", b"not a docx")
    with pytest.raises(ValueError, match="FILE_CONTENT_INVALID"):
        validate_upload("lesson.pdf", "application/pdf", b"not a pdf")


def test_validate_upload_accepts_utf8_csv_and_valid_xlsx():
    csv_content = "word,meaning\napple,苹果".encode()
    assert validate_upload("items.csv", "text/csv", csv_content)

    xlsx_content = make_xlsx([("word", "meaning"), ("apple", "苹果")])
    assert validate_upload("items.xlsx", "application/octet-stream", xlsx_content)
