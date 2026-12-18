import csv
import io
from pathlib import Path


def _decode_text(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("文件必须使用 UTF-8 编码") from exc


def _normalize_headers(headers: list[str | None]) -> list[str]:
    normalized = [str(value).strip() if value is not None else "" for value in headers]
    if not normalized or not any(normalized):
        raise ValueError("文件缺少表头")
    if any(not value for value in normalized):
        raise ValueError("表头不能为空")
    if len(set(normalized)) != len(normalized):
        raise ValueError("表头不能重复")
    return normalized


def parse_csv_or_tsv(filename: str, content: bytes) -> list[dict]:
    text = _decode_text(content)
    dialect = "excel-tab" if Path(filename).suffix.lower() == ".tsv" else "excel"
    reader = csv.reader(io.StringIO(text, newline=""), dialect=dialect, strict=True)
    try:
        headers = _normalize_headers(next(reader, []))
        records = []
        for row_no, values in enumerate(reader, start=2):
            if not values or all(not value.strip() for value in values):
                continue
            if len(values) != len(headers):
                raise ValueError(f"第 {row_no} 行列数与表头不一致")
            records.append({**dict(zip(headers, values)), "row_no": row_no})
        return records
    except csv.Error as exc:
        raise ValueError("CSV/TSV 文件格式错误") from exc


def parse_xlsx(filename: str, content: bytes) -> list[dict]:
    import openpyxl

    workbook = None
    try:
        workbook = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        sheet = workbook.active
        rows = sheet.iter_rows(values_only=True)
        headers = _normalize_headers(list(next(rows, ())))
        records = []
        for row_no, values in enumerate(rows, start=2):
            padded_values = list(values[: len(headers)])
            if len(values) > len(headers) and any(value is not None for value in values[len(headers) :]):
                raise ValueError(f"第 {row_no} 行列数与表头不一致")
            padded_values.extend([None] * (len(headers) - len(padded_values)))
            if all(value is None or (isinstance(value, str) and not value.strip()) for value in padded_values):
                continue
            records.append({**dict(zip(headers, padded_values)), "row_no": row_no})
        return records
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("XLSX 文件无法读取，请确认文件未损坏") from exc
    finally:
        if workbook is not None:
            workbook.close()


def parse_docx(filename: str, content: bytes) -> list[dict]:
    from docx import Document

    try:
        document = Document(io.BytesIO(content))
        records = [
            {"row_no": index + 1, "content": paragraph.text.strip()}
            for index, paragraph in enumerate(document.paragraphs)
            if paragraph.text.strip()
        ]
        row_index = len(records)
        for table in document.tables:
            for row in table.rows:
                row_index += 1
                records.append({"row_no": row_index, "content": " | ".join(cell.text.strip() for cell in row.cells)})
        return records
    except Exception as exc:
        raise ValueError("DOCX 文件无法读取，请确认文件未损坏") from exc


def parse_pdf_text(filename: str, content: bytes) -> list[dict]:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(content), strict=True)
        if len(reader.pages) > 500:
            raise ValueError("PDF 页数超过限制")
        records = []
        row_no = 1
        for page in reader.pages:
            text = page.extract_text() or ""
            for line in text.splitlines():
                if line.strip():
                    records.append({"row_no": row_no, "content": line.strip()})
                    row_no += 1
        return records
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("PDF 文件无法读取，请确认是文本型 PDF 且文件未损坏") from exc


def parse_text(filename: str, content: bytes) -> list[dict]:
    text = _decode_text(content)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return [{"row_no": index + 1, "content": line} for index, line in enumerate(lines)]
