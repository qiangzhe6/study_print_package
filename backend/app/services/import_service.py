import hashlib
import io
import zipfile
from pathlib import Path

from app.core.config import settings
from app.parsers.parsers import parse_csv_or_tsv, parse_text, parse_xlsx

ALLOWED_EXTENSIONS = {".csv", ".tsv", ".xlsx", ".txt", ".docx", ".pdf"}
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 5000


def _validate_office_archive(content: bytes, required_entries: set[str]) -> bool:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ARCHIVE_ENTRIES:
                return False
            if sum(entry.file_size for entry in entries) > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                return False
            return required_entries.issubset({entry.filename for entry in entries})
    except (OSError, zipfile.BadZipFile):
        return False


def validate_upload(filename: str, mime_type: str, content: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError("FILE_TYPE_NOT_SUPPORTED")
    if len(content) > MAX_FILE_BYTES:
        raise ValueError("FILE_TOO_LARGE")
    if not content:
        raise ValueError("FILE_EMPTY")
    if suffix == ".xlsx" and not _validate_office_archive(
        content, {"[Content_Types].xml", "xl/workbook.xml"}
    ):
        raise ValueError("FILE_CONTENT_INVALID")
    if suffix == ".docx" and not _validate_office_archive(
        content, {"[Content_Types].xml", "word/document.xml"}
    ):
        raise ValueError("FILE_CONTENT_INVALID")
    if suffix == ".pdf" and b"%PDF-" not in content[:1024]:
        raise ValueError("FILE_CONTENT_INVALID")
    if suffix in {".csv", ".tsv", ".txt"}:
        try:
            content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("FILE_ENCODING_INVALID") from exc
    return hashlib.sha256(content).hexdigest()


def save_private_upload(filename: str, content: bytes, file_hash: str) -> Path:
    directory = Path(settings.private_storage_dir) / "uploads"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{file_hash}{Path(filename).suffix.lower()}"
    path.write_bytes(content)
    return path


def parse_supported_file(filename: str, content: bytes, template_code: str | None = None) -> list[dict]:
    suffix = Path(filename).suffix.lower()
    if suffix in (".csv", ".tsv"):
        return parse_csv_or_tsv(filename, content)
    if suffix == ".xlsx":
        if template_code in {"v12_english", "v12_unified_english"}:
            from app.parsers.v12_english_parsers import parse_v12_english_xlsx
            parsed = parse_v12_english_xlsx(content)
            records = []
            for sheet_name, rows in parsed.items():
                for record in rows:
                    records.append({**record, "_v12_sheet": sheet_name})
            return records
        if template_code in {"v12_chinese", "v12_unified_chinese"}:
            from app.parsers.v12_chinese_parsers import parse_v12_chinese_xlsx
            parsed = parse_v12_chinese_xlsx(content)
            records = []
            for sheet_name, rows in parsed.items():
                for record in rows:
                    records.append({**record, "_v12_sheet": sheet_name})
            return records
        if template_code in {"v12_unified_math", "v12_math"}:
            from app.parsers.v12_math_parsers import parse_v12_math_xlsx
            parsed = parse_v12_math_xlsx(content)
            records = []
            for sheet_name, rows in parsed.items():
                for record in rows:
                    records.append({**record, "_v12_sheet": sheet_name})
            return records
        if template_code == "math_word_problem_v11":
            from app.parsers.v11_parsers import parse_math_word_problem_xlsx
            return parse_math_word_problem_xlsx(content)
        if template_code == "chinese_vocab_v11":
            from app.parsers.v11_content_parsers import parse_chinese_vocab_xlsx
            return parse_chinese_vocab_xlsx(content)
        if template_code == "chinese_text_v11":
            from app.parsers.v11_content_parsers import parse_chinese_text_xlsx
            return parse_chinese_text_xlsx(content)
        if template_code == "reading_passage_v11":
            from app.parsers.v11_content_parsers import parse_reading_passage_xlsx
            return parse_reading_passage_xlsx(content)
        if template_code == "reading_question_v11":
            from app.parsers.v11_content_parsers import parse_reading_question_xlsx
            return parse_reading_question_xlsx(content)
        if template_code == "english_exercise_v11":
            from app.parsers.v11_content_parsers import parse_english_exercise_xlsx
            return parse_english_exercise_xlsx(content)
        if template_code == "writing_task_v11":
            from app.parsers.v11_content_parsers import parse_writing_task_xlsx
            return parse_writing_task_xlsx(content)
        return parse_xlsx(filename, content)
    if suffix == ".txt":
        return parse_text(filename, content)
    if suffix == ".docx":
        from app.parsers.parsers import parse_docx
        return parse_docx(filename, content)
    if suffix == ".pdf":
        from app.parsers.parsers import parse_pdf_text
        return parse_pdf_text(filename, content)
    raise ValueError("FILE_TYPE_NOT_SUPPORTED")
