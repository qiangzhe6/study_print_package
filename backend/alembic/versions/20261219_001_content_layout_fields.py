"""V1.3 content structure for domestic textbook layouts.

Adds character category (一类字/二类字), stroke/radical metadata, English word
forms, and writing task subject/picture prompt fields. All columns are nullable
or server-defaulted so existing published content remains readable.

Revision ID: 20261219_001
Revises: 20261218_001
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261219_001"
down_revision = "20261218_001"
branch_labels = None
dependencies = None


ENGLISH_WRITING_GENRES = (
    "单词书写",
    "句子仿写",
    "字母与单词书写",
    "情景对话写作",
    "看图写句子",
)


def upgrade() -> None:
    op.add_column("chinese_items", sa.Column("character_category", sa.String(length=20), nullable=True))
    op.add_column("chinese_items", sa.Column("radical", sa.String(length=40), nullable=True))
    op.add_column("chinese_items", sa.Column("stroke_count", sa.Integer(), nullable=True))
    op.add_column("chinese_items", sa.Column("structure", sa.String(length=40), nullable=True))
    op.add_column("chinese_items", sa.Column("stroke_order", sa.Text(), nullable=True))
    op.add_column("chinese_items", sa.Column("words_json", postgresql.JSONB(), nullable=True))

    op.add_column("english_items", sa.Column("example_sentence", sa.Text(), nullable=True))
    op.add_column("english_items", sa.Column("plural_form", sa.String(length=120), nullable=True))
    op.add_column("english_items", sa.Column("past_form", sa.String(length=120), nullable=True))

    op.add_column(
        "reading_passages",
        sa.Column("subject_code", sa.String(length=20), nullable=False, server_default="chinese"),
    )
    op.add_column("reading_passages", sa.Column("semester", sa.String(length=20), nullable=True))
    op.add_column("reading_passages", sa.Column("unit_name", sa.String(length=120), nullable=True))

    op.add_column(
        "writing_tasks",
        sa.Column("subject_code", sa.String(length=20), nullable=False, server_default="chinese"),
    )
    op.add_column("writing_tasks", sa.Column("picture_prompt", sa.Text(), nullable=True))
    op.add_column("writing_tasks", sa.Column("semester", sa.String(length=20), nullable=True))
    op.add_column("writing_tasks", sa.Column("unit_name", sa.String(length=120), nullable=True))

    genres = ", ".join(f"'{genre}'" for genre in ENGLISH_WRITING_GENRES)
    op.execute(sa.text(f"UPDATE writing_tasks SET subject_code = 'english' WHERE genre IN ({genres})"))
    op.execute(sa.text("""
        UPDATE reading_passages rp
        SET subject_code = 'english'
        FROM v12_contents vc
        WHERE vc.legacy_table = 'reading_passages'
          AND vc.legacy_id = rp.id
          AND vc.subject_code = 'english'
    """))


def downgrade() -> None:
    op.drop_column("writing_tasks", "unit_name")
    op.drop_column("writing_tasks", "semester")
    op.drop_column("writing_tasks", "picture_prompt")
    op.drop_column("writing_tasks", "subject_code")
    op.drop_column("reading_passages", "unit_name")
    op.drop_column("reading_passages", "semester")
    op.drop_column("reading_passages", "subject_code")
    op.drop_column("english_items", "past_form")
    op.drop_column("english_items", "plural_form")
    op.drop_column("english_items", "example_sentence")
    op.drop_column("chinese_items", "words_json")
    op.drop_column("chinese_items", "stroke_order")
    op.drop_column("chinese_items", "structure")
    op.drop_column("chinese_items", "stroke_count")
    op.drop_column("chinese_items", "radical")
    op.drop_column("chinese_items", "character_category")
