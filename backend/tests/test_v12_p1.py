from sqlalchemy import text

from app.db import SessionLocal
from app.models.models import (
    V12Content, V12ContentGrade, V12ContentTextbookRelation,
    V12SpecialTag, V12ContentTagRelation, V12ContentSource,
    V12Paper, V12PaperItem, V12MathGenerationRule,
)


def test_v12_migration_is_at_p1_revision():
    db = SessionLocal()
    try:
        revision = db.execute(text("select version_num from alembic_version")).scalar()
        assert revision == "20261219_002"
    finally:
        db.close()


def test_v12_orm_models_map_all_base_tables():
    db = SessionLocal()
    try:
        models = [
            V12Content, V12ContentGrade, V12ContentTextbookRelation,
            V12SpecialTag, V12ContentTagRelation, V12ContentSource,
            V12Paper, V12PaperItem, V12MathGenerationRule,
        ]
        tables = {model.__tablename__ for model in models}
        assert tables == {
            "v12_contents", "v12_content_grades", "v12_content_textbook_relations",
            "v12_special_tags", "v12_content_tag_relations", "v12_content_sources",
            "v12_papers", "v12_paper_items", "v12_math_generation_rules",
        }
        for model in models:
            assert db.query(model).count() >= 0
    finally:
        db.close()
