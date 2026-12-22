"""Curriculum outline units and English exercise semester support.

Adds the ``curriculum_units`` table used to describe each subject / grade /
semester / unit structure (with knowledge points and provenance), and adds a
nullable ``semester`` column to ``english_exercises``.  Existing data remains
readable because the new columns are nullable or server-defaulted.

Revision ID: 20261219_002
Revises: 20261219_001
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261219_002"
down_revision = "20261219_001"
branch_labels = None
dependencies = None


def upgrade() -> None:
    op.create_table(
        "curriculum_units",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("unit_code", sa.String(length=80), nullable=False, unique=True),
        sa.Column("subject_code", sa.String(length=20), nullable=False),
        sa.Column("grade_id", sa.BigInteger(), sa.ForeignKey("grades.id"), nullable=False),
        sa.Column("semester", sa.String(length=20), nullable=False),
        sa.Column("unit_no", sa.Integer(), nullable=False),
        sa.Column("unit_name", sa.String(length=120), nullable=False),
        sa.Column("theme", sa.String(length=160), nullable=True),
        sa.Column("knowledge_points", postgresql.JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("source_note", sa.Text(), nullable=True),
        sa.Column("rights_basis", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("subject_code IN ('math','chinese','english')", name="ck_curriculum_units_subject"),
        sa.CheckConstraint("semester IN ('上册','下册')", name="ck_curriculum_units_semester"),
        sa.CheckConstraint("status IN ('draft','review','published','disabled')", name="ck_curriculum_units_status"),
        sa.UniqueConstraint("subject_code", "grade_id", "semester", "unit_name", name="uq_curriculum_unit_name"),
    )
    op.create_index(
        "idx_curriculum_units_filters",
        "curriculum_units",
        ["subject_code", "grade_id", "semester", "status"],
    )
    op.add_column("english_exercises", sa.Column("semester", sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column("english_exercises", "semester")
    op.drop_index("idx_curriculum_units_filters", table_name="curriculum_units")
    op.drop_table("curriculum_units")
