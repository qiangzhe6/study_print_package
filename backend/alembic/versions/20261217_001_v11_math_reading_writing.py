"""V1.1 add data and print workflow fields

Revision ID: 20261217_001
Revises: 20261216_001
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261217_001"
down_revision = "20261216_001"
branch_labels = None
dependencies = None


def upgrade() -> None:
    op.add_column("math_word_problems", sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("math_word_problems", sa.Column("knowledge_tags", postgresql.JSONB(), nullable=False, server_default="[]"))
    op.add_column("math_word_problems", sa.Column("options_json", postgresql.JSONB(), nullable=True))
    op.create_index("idx_math_problem_catalog", "math_word_problems", ["grade_id", "semester", "unit_name", "difficulty", "status"])

    op.create_table(
        "reading_passages",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("passage_code", sa.String(length=80), nullable=False, unique=True),
        sa.Column("grade_id", sa.Integer(), sa.ForeignKey("grades.id"), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("genre", sa.String(length=40), nullable=True),
        sa.Column("difficulty", sa.String(length=20), nullable=True),
        sa.Column("source_file_id", sa.BigInteger(), sa.ForeignKey("source_files.id"), nullable=True),
        sa.Column("source_note", sa.Text(), nullable=True),
        sa.Column("rights_basis", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
    )
    op.create_table(
        "reading_questions",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("passage_id", sa.BigInteger(), sa.ForeignKey("reading_passages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("question_no", sa.Integer(), nullable=False),
        sa.Column("question_type", sa.String(length=40), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("options_json", postgresql.JSONB(), nullable=True),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("points", sa.Integer(), nullable=True),
        sa.UniqueConstraint("passage_id", "question_no", name="uq_reading_passage_question"),
    )
    op.create_table(
        "english_exercises",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("grade_id", sa.Integer(), sa.ForeignKey("grades.id"), nullable=True),
        sa.Column("unit_name", sa.String(length=120), nullable=True),
        sa.Column("exercise_type", sa.String(length=40), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("difficulty", sa.String(length=20), nullable=True),
        sa.Column("source_file_id", sa.BigInteger(), sa.ForeignKey("source_files.id"), nullable=True),
        sa.Column("source_note", sa.Text(), nullable=True),
        sa.Column("rights_basis", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
    )
    op.create_table(
        "writing_tasks",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("grade_id", sa.Integer(), sa.ForeignKey("grades.id"), nullable=True),
        sa.Column("genre", sa.String(length=40), nullable=False),
        sa.Column("title_or_prompt", sa.String(length=255), nullable=False),
        sa.Column("requirements", sa.Text(), nullable=True),
        sa.Column("suggested_length", sa.String(length=40), nullable=True),
        sa.Column("writing_lines", sa.Integer(), nullable=True),
        sa.Column("outline_tips", sa.Text(), nullable=True),
        sa.Column("rubric", sa.Text(), nullable=True),
        sa.Column("source_file_id", sa.BigInteger(), sa.ForeignKey("source_files.id"), nullable=True),
        sa.Column("source_note", sa.Text(), nullable=True),
        sa.Column("rights_basis", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
    )

    op.add_column("import_jobs", sa.Column("template_code", sa.String(length=60), nullable=True))
    op.add_column("import_jobs", sa.Column("replace_existing", sa.Boolean(), nullable=False, server_default="false"))

    op.add_column("chinese_items", sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("chinese_items", sa.Column("dictation_prompt", sa.Text(), nullable=True))
    op.add_column("chinese_items", sa.Column("memorize_scope", sa.Text(), nullable=True))
    op.add_column("chinese_items", sa.Column("prompt_mode", sa.String(length=30), nullable=True))

    op.add_column("print_jobs", sa.Column("template_code", sa.String(length=60), nullable=True))
    op.add_column("print_jobs", sa.Column("settings_json", postgresql.JSONB(), nullable=False, server_default="{}"))


def downgrade() -> None:
    op.drop_table("writing_tasks")
    op.drop_table("english_exercises")
    op.drop_table("reading_questions")
    op.drop_table("reading_passages")
    op.drop_column("print_jobs", "settings_json")
    op.drop_column("print_jobs", "template_code")
    op.drop_column("chinese_items", "prompt_mode")
    op.drop_column("chinese_items", "memorize_scope")
    op.drop_column("chinese_items", "dictation_prompt")
    op.drop_column("chinese_items", "sort_order")
    op.drop_column("import_jobs", "replace_existing")
    op.drop_column("import_jobs", "template_code")
    op.drop_index("idx_math_problem_catalog", table_name="math_word_problems")
    op.drop_column("math_word_problems", "options_json")
    op.drop_column("math_word_problems", "knowledge_tags")
    op.drop_column("math_word_problems", "sort_order")
