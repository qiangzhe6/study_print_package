"""initial schema

Revision ID: 20261216_001
Revises:
Create Date: 2026-12-16
"""
from pathlib import Path
from alembic import op

revision = "20261216_001"
down_revision = None
branch_labels = None
dependencies = None


def upgrade() -> None:
    schema = Path(__file__).resolve().parents[3] / "sql" / "schema.sql"
    for statement in schema.read_text(encoding="utf-8").split(";"):
        statement = statement.strip()
        if statement:
            op.execute(statement)


def downgrade() -> None:
    tables = [
        "system_configs", "content_audit_logs", "admin_audit_logs", "feedback", "print_jobs",
        "math_generation_records", "english_items", "chinese_items", "math_word_problems",
        "staging_records", "import_jobs", "source_files", "content_categories",
        "textbook_versions", "grades", "subjects", "role_permissions", "admins",
        "permissions", "roles", "users",
    ]
    for table in tables:
        op.execute(f'DROP TABLE IF EXISTS "{table}" CASCADE')
