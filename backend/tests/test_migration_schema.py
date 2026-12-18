from pathlib import Path


def test_initial_schema_is_split_into_individual_statements():
    schema_path = Path(__file__).resolve().parents[2] / "sql" / "schema.sql"
    statements = [part.strip() for part in schema_path.read_text(encoding="utf-8").split(";") if part.strip()]

    assert len(statements) > 20
    assert any("CREATE EXTENSION IF NOT EXISTS pgcrypto" in statement for statement in statements)
    assert any("CREATE TABLE IF NOT EXISTS import_jobs" in statement for statement in statements)
    assert any("ON CONFLICT (grade_number) DO NOTHING" in statement for statement in statements)
    assert not any(statement.endswith(";;") for statement in statements)
