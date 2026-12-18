"""V1.2 unified three-subject content base.

Revision ID: 20261218_001
Revises: 20261217_001
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261218_001"
down_revision = "20261217_001"
branch_labels = None
dependencies = None


def upgrade() -> None:
    op.create_table(
        "v12_contents",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("content_code", sa.String(length=80), nullable=False),
        sa.Column("subject_code", sa.String(length=20), nullable=False),
        sa.Column("content_type", sa.String(length=40), nullable=False),
        sa.Column("grade_id", sa.Integer(), sa.ForeignKey("grades.id"), nullable=True),
        sa.Column("semester", sa.String(length=20), nullable=True),
        sa.Column("textbook_version_id", sa.BigInteger(), sa.ForeignKey("textbook_versions.id"), nullable=True),
        sa.Column("unit_code", sa.String(length=80), nullable=True),
        sa.Column("lesson_code", sa.String(length=80), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("source_file_id", sa.BigInteger(), sa.ForeignKey("source_files.id"), nullable=True),
        sa.Column("source_note", sa.Text(), nullable=True),
        sa.Column("rights_basis", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("legacy_table", sa.String(length=80), nullable=True),
        sa.Column("legacy_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("content_code", name="uq_v12_content_code"),
        sa.CheckConstraint("subject_code IN ('math','chinese','english')", name="ck_v12_subject"),
        sa.CheckConstraint("status IN ('draft','review','published','disabled')", name="ck_v12_status"),
    )
    op.create_index("idx_v12_content_filters", "v12_contents", ["subject_code", "content_type", "grade_id", "status"])
    op.create_index("idx_v12_content_legacy", "v12_contents", ["legacy_table", "legacy_id"])

    op.create_table(
        "v12_content_grades",
        sa.Column("content_id", sa.BigInteger(), sa.ForeignKey("v12_contents.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("grade_id", sa.Integer(), sa.ForeignKey("grades.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("relation_type", sa.String(length=20), nullable=False, server_default="applicable"),
        sa.UniqueConstraint("content_id", "grade_id", name="uq_v12_content_grade"),
    )

    op.create_table(
        "v12_content_textbook_relations",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("relation_code", sa.String(length=80), nullable=False),
        sa.Column("content_id", sa.BigInteger(), sa.ForeignKey("v12_contents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("textbook_version_id", sa.BigInteger(), sa.ForeignKey("textbook_versions.id"), nullable=True),
        sa.Column("semester", sa.String(length=20), nullable=True),
        sa.Column("unit_code", sa.String(length=80), nullable=True),
        sa.Column("lesson_code", sa.String(length=80), nullable=True),
        sa.Column("relation_type", sa.String(length=40), nullable=False, server_default="textbook"),
        sa.Column("relation_note", sa.Text(), nullable=True),
        sa.UniqueConstraint("relation_code", name="uq_v12_relation_code"),
    )

    op.create_table(
        "v12_special_tags",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("tag_code", sa.String(length=80), nullable=False),
        sa.Column("tag_type", sa.String(length=40), nullable=False),
        sa.Column("tag_name", sa.String(length=120), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default="true"),
        sa.UniqueConstraint("tag_code", name="uq_v12_tag_code"),
    )

    op.create_table(
        "v12_content_tag_relations",
        sa.Column("content_id", sa.BigInteger(), sa.ForeignKey("v12_contents.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("tag_id", sa.BigInteger(), sa.ForeignKey("v12_special_tags.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("priority", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("relation_note", sa.Text(), nullable=True),
    )

    op.create_table(
        "v12_content_sources",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("content_id", sa.BigInteger(), sa.ForeignKey("v12_contents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_name", sa.String(length=255), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("author_org", sa.String(length=255), nullable=True),
        sa.Column("license_type", sa.String(length=80), nullable=False),
        sa.Column("license_url", sa.Text(), nullable=True),
        sa.Column("license_evidence", sa.Text(), nullable=True),
        sa.Column("commercial_allowed", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("attribution_required", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.create_table(
        "v12_papers",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("paper_code", sa.String(length=80), nullable=False),
        sa.Column("subject_code", sa.String(length=20), nullable=False),
        sa.Column("paper_title", sa.String(length=255), nullable=False),
        sa.Column("grade_scope", sa.String(length=40), nullable=True),
        sa.Column("semester", sa.String(length=20), nullable=True),
        sa.Column("paper_type", sa.String(length=40), nullable=True),
        sa.Column("total_score", sa.Numeric(8, 2), nullable=True),
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
        sa.Column("source_file_name", sa.String(length=255), nullable=True),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("license_type", sa.String(length=80), nullable=True),
        sa.Column("preserve_original_layout", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("original_file_key", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.UniqueConstraint("paper_code", name="uq_v12_paper_code"),
    )

    op.create_table(
        "v12_paper_items",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("paper_id", sa.BigInteger(), sa.ForeignKey("v12_papers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_no", sa.Integer(), nullable=False),
        sa.Column("content_id", sa.BigInteger(), sa.ForeignKey("v12_contents.id"), nullable=True),
        sa.Column("section_name", sa.String(length=120), nullable=True),
        sa.Column("question_type", sa.String(length=40), nullable=True),
        sa.Column("score", sa.Numeric(8, 2), nullable=True),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("answer_text", sa.Text(), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=True),
        sa.Column("extract_to_bank", sa.Boolean(), nullable=False, server_default="false"),
        sa.UniqueConstraint("paper_id", "item_no", name="uq_v12_paper_item_no"),
    )

    op.create_table(
        "v12_math_generation_rules",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("rule_code", sa.String(length=80), nullable=False),
        sa.Column("grade_scope", sa.String(length=40), nullable=False),
        sa.Column("calculation_type", sa.String(length=40), nullable=False),
        sa.Column("operators", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("number_min", sa.Integer(), nullable=True),
        sa.Column("number_max", sa.Integer(), nullable=True),
        sa.Column("digit_scope", sa.String(length=40), nullable=True),
        sa.Column("denominator_scope", sa.String(length=40), nullable=True),
        sa.Column("step_count", sa.Integer(), nullable=True),
        sa.Column("difficulty", sa.String(length=20), nullable=True),
        sa.Column("allow_parentheses", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("question_count_default", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("answer_rule", sa.Text(), nullable=True),
        sa.Column("dedup_rule", sa.String(length=40), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.UniqueConstraint("rule_code", name="uq_v12_math_rule_code"),
    )


def downgrade() -> None:
    op.drop_table("v12_math_generation_rules")
    op.drop_table("v12_paper_items")
    op.drop_table("v12_papers")
    op.drop_table("v12_content_sources")
    op.drop_table("v12_content_tag_relations")
    op.drop_table("v12_special_tags")
    op.drop_table("v12_content_textbook_relations")
    op.drop_table("v12_content_grades")
    op.drop_index("idx_v12_content_legacy", table_name="v12_contents")
    op.drop_index("idx_v12_content_filters", table_name="v12_contents")
    op.drop_table("v12_contents")
