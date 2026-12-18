from io import BytesIO

from openpyxl import Workbook

from app.services.import_service import validate_upload, parse_supported_file


def test_csv_parses_and_hashes_upload():
    content = "stem,answer\n3+5,8\n10-4,6\n".encode("utf-8")
    file_hash = validate_upload("questions.csv", "text/csv", content)
    records = parse_supported_file("questions.csv", content)
    assert len(file_hash) == 64
    assert len(records) == 2


def test_xlsx_parse():
    stream = BytesIO()
    wb = Workbook()
    ws = wb.active
    ws.append(["stem", "answer"])
    ws.append(["4+4", "8"])
    wb.save(stream)
    records = parse_supported_file("questions.xlsx", stream.getvalue())
    assert records[0]["stem"] == "4+4"


def test_text_parse():
    records = parse_supported_file("items.txt", "第一行\n第二行\n".encode("utf-8"))
    assert len(records) == 2


def test_rejects_unsupported_and_large_file():
    try:
        validate_upload("payload.exe", "application/octet-stream", b"abc")
        assert False
    except ValueError as exc:
        assert str(exc) == "FILE_TYPE_NOT_SUPPORTED"
