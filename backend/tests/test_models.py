import app.models.models  # noqa: F401
from app.models.base import Base


def test_required_models_exist():
    required = {
        "users", "admins", "roles", "subjects", "grades", "textbook_versions",
        "source_files", "import_jobs", "staging_records", "math_word_problems",
        "chinese_items", "english_items", "math_generation_records", "print_jobs",
        "feedback", "content_audit_logs", "system_configs",
    }
    assert required.issubset(set(Base.metadata.tables))


def test_import_status_constraint_exists():
    import_job = Base.metadata.tables["import_jobs"]
    names = {constraint.name for constraint in import_job.constraints}
    assert "ck_import_status" in names
