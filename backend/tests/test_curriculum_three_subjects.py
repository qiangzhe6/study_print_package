from fastapi.testclient import TestClient
import re

from app.curriculum.outline import (
    MATH_UNITS,
    PROVENANCE_ORIGINAL,
    PROVENANCE_USER,
    SEMESTERS,
    chinese_unit_count,
    english_unit_count,
    is_allowed_provenance,
    provenance_type,
)
from app.db import SessionLocal
from app.main import app
from app.models.models import (
    ChineseItem,
    CurriculumUnit,
    EnglishExercise,
    EnglishItem,
    Grade,
    MathWordProblem,
    ReadingPassage,
    WritingTask,
)
from app.services.curriculum_seed import seed_curriculum

SUBJECTS = ("math", "chinese", "english")


def _grade_ids(db):
    return {row.grade_number: row.id for row in db.query(Grade).all()}


def test_curriculum_units_cover_all_grades_semesters_subjects():
    db = SessionLocal()
    try:
        grade_ids = _grade_ids(db)
        units = db.query(CurriculumUnit).filter_by(status="published").all()
        expected_units = sum(
            len(MATH_UNITS[key])
            + chinese_unit_count(int(key[0]), "上册" if key.endswith("A") else "下册")
            + english_unit_count(int(key[0]), "上册" if key.endswith("A") else "下册")
            for key in (
                f"{grade}{suffix}" for grade in range(1, 7) for suffix in ("A", "B")
            )
        )
        assert len(units) == expected_units
        assert len(units) == 270
        for grade in range(1, 7):
            for semester in SEMESTERS:
                for subject in SUBJECTS:
                    subject_units = [
                        row
                        for row in units
                        if row.grade_id == grade_ids[grade]
                        and row.semester == semester
                        and row.subject_code == subject
                    ]
                    assert len(subject_units) >= 1, (grade, semester, subject)
                    if subject == "chinese":
                        assert len(subject_units) == chinese_unit_count(grade, semester)
                        assert sorted(row.unit_no for row in subject_units) == list(
                            range(1, chinese_unit_count(grade, semester) + 1)
                        )
                        assert all(row.unit_name.startswith("第") and row.unit_name.endswith("单元") for row in subject_units)
                    if subject == "english":
                        assert len(subject_units) == english_unit_count(grade, semester)
                        assert sorted(row.unit_no for row in subject_units) == list(
                            range(1, english_unit_count(grade, semester) + 1)
                        )
                        assert all(re.match(r"^Unit \d+$", row.unit_name) for row in subject_units)
        assert all(row.source_note for row in units)
        assert all(provenance_type(row.rights_basis) == PROVENANCE_ORIGINAL for row in units)
        # Every published item in unit-scoped subjects must point at a real numbered unit.
        for model, prefix in (
            (ChineseItem, "第"),
            (EnglishItem, "Unit "),
            (EnglishExercise, "Unit "),
            (ReadingPassage, None),
            (WritingTask, None),
        ):
            rows = db.query(model).filter_by(status="published").all()
            assert rows
            for row in rows:
                if prefix is not None:
                    assert (row.unit_name or "").startswith(prefix), (model.__name__, row.id, row.unit_name)
                else:
                    assert (row.unit_name or "").startswith("第") or (row.unit_name or "").startswith("Unit "), (
                        model.__name__,
                        row.id,
                        row.unit_name,
                    )
    finally:
        db.close()

    client = TestClient(app)
    response = client.get(
        "/api/v1/mini/curriculum/units",
        params={"subject": "math", "grade": 1, "semester": "上册"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == len(
        [u for u in body["items"] if u["subject"] == "math" and u["grade"] == 1 and u["semester"] == "上册"]
    )
    assert body["total"] >= 8
    first = body["items"][0]
    assert first["unit_name"]
    assert first["source_note"]
    assert first["rights_basis"] == PROVENANCE_ORIGINAL


def test_mini_catalog_reports_real_coverage_and_filters():
    db = SessionLocal()
    try:
        grade_ids = _grade_ids(db)
        expected_calculation = {}
        for grade in range(1, 7):
            expected_calculation[grade] = {}
            for semester in SEMESTERS:
                expected_calculation[grade][semester] = (
                    db.query(MathWordProblem)
                    .filter_by(
                        status="published",
                        grade_id=grade_ids[grade],
                        semester=semester,
                        question_type="计算练习",
                    )
                    .count()
                )

        client = TestClient(app)
        for grade in (1, 3, 6):
            catalog = client.get("/api/v1/mini/catalog", params={"grade": grade})
            assert catalog.status_code == 200
            payload = catalog.json()
            assert payload["grade"] == grade
            assert len(payload["coverage"]) == 2
            codes = {(item["subject"], item["code"]) for item in payload["content_types"]}
            assert ("math", "calculation") in codes
            assert ("math", "word_problem") in codes
            assert ("chinese", "character") in codes
            assert ("english", "exercise") in codes
            for entry in payload["coverage"]:
                semester = entry["semester"]
                counts = entry["subjects"]
                assert counts["math"]["word_problem"] >= 5
                assert counts["math"]["calculation"] == expected_calculation[grade][semester]
                for code in ("character", "word", "dictation", "poem", "article", "reading", "writing"):
                    assert counts["chinese"][code] >= 1, (grade, semester, code)
                for code in ("word", "phrase", "sentence", "exercise", "reading", "writing"):
                    assert counts["english"][code] >= 1, (grade, semester, code)
                assert counts["english"]["exercise"] >= 6
            for subject in SUBJECTS:
                for semester in SEMESTERS:
                    assert payload["unit_counts"][semester][subject] >= 1

        calc = client.get(
            "/api/v1/mini/content",
            params={"subject": "math", "grade": 1, "content_type": "calculation", "semester": "上册", "limit": 10},
        )
        assert calc.status_code == 200
        calc_items = calc.json()["items"]
        assert calc_items
        assert all(item["question_type"] == "计算练习" for item in calc_items)
        assert all(item["content_type"] == "calculation" for item in calc_items)
        assert all(item["source_note"] and item["rights_basis"] for item in calc_items)
        assert all(provenance_type(item["rights_basis"]) == PROVENANCE_USER for item in calc_items)

        word = client.get(
            "/api/v1/mini/content",
            params={"subject": "math", "grade": 3, "content_type": "word_problem", "semester": "下册", "limit": 20},
        )
        assert word.status_code == 200
        word_items = word.json()["items"]
        assert word_items
        assert all(item["question_type"] != "计算练习" for item in word_items)
        assert all(item["source_note"] and item["rights_basis"] for item in word_items)

        unit_name = word_items[0]["unit_name"]
        unit_filtered = client.get(
            "/api/v1/mini/content",
            params={
                "subject": "math",
                "grade": 3,
                "content_type": "word_problem",
                "semester": "下册",
                "unit_name": unit_name,
                "limit": 20,
            },
        )
        assert unit_filtered.status_code == 200
        assert all(item["unit_name"] == unit_name for item in unit_filtered.json()["items"])

        for subject, content_type in (
            ("chinese", "character"),
            ("chinese", "dictation"),
            ("chinese", "poem"),
            ("chinese", "reading"),
            ("chinese", "writing"),
            ("english", "word"),
            ("english", "exercise"),
            ("english", "reading"),
            ("english", "writing"),
        ):
            response = client.get(
                "/api/v1/mini/content",
                params={"subject": subject, "grade": 1, "content_type": content_type, "semester": "上册", "limit": 10},
            )
            assert response.status_code == 200
            items = response.json()["items"]
            assert items, (subject, content_type)
            assert all(item.get("source_note") and item.get("rights_basis") for item in items), (subject, content_type)
    finally:
        db.close()


def test_reading_writing_and_english_exercise_filters_and_sources():
    db = SessionLocal()
    try:
        grade_ids = _grade_ids(db)
        for grade in range(1, 7):
            for semester in SEMESTERS:
                for subject in ("chinese", "english"):
                    passage_count = (
                        db.query(ReadingPassage)
                        .filter_by(
                            status="published",
                            grade_id=grade_ids[grade],
                            semester=semester,
                            subject_code=subject,
                        )
                        .count()
                    )
                    assert passage_count >= 1, (grade, semester, subject)
                    writing_count = (
                        db.query(WritingTask)
                        .filter_by(
                            status="published",
                            grade_id=grade_ids[grade],
                            semester=semester,
                            subject_code=subject,
                        )
                        .count()
                    )
                    assert writing_count >= 2, (grade, semester, subject)
                assert (
                    db.query(EnglishExercise)
                    .filter_by(status="published", grade_id=grade_ids[grade], semester=semester)
                    .count()
                    >= 6
                )
    finally:
        db.close()

    client = TestClient(app)
    reading = client.get(
        "/api/v1/mini/reading/passages",
        params={"grade": 2, "subject": "english", "semester": "下册"},
    )
    assert reading.status_code == 200
    passages = reading.json()["items"]
    assert passages
    assert all(item["subject_code"] == "english" and item["semester"] == "下册" for item in passages)
    # Reading is scoped by grade/semester only; unit selection does not limit passages.
    assert len({item["unit_name"] for item in passages}) >= 1
    assert all(item["source_note"] and item["rights_basis"] for item in passages)

    chinese_reading = client.get(
        "/api/v1/mini/reading/passages",
        params={"grade": 2, "subject": "chinese", "semester": "上册"},
    )
    assert chinese_reading.status_code == 200
    assert chinese_reading.json()["items"]
    assert all(item["source_note"] and item["rights_basis"] for item in chinese_reading.json()["items"])

    writing = client.get(
        "/api/v1/mini/writing/tasks",
        params={"grade": 2, "subject": "chinese", "semester": "下册", "unit_name": "第一单元"},
    )
    assert writing.status_code == 200
    tasks = writing.json()["items"]
    assert tasks
    assert all(item["subject_code"] == "chinese" and item["title_or_prompt"] for item in tasks)
    assert all(item["semester"] == "下册" for item in tasks)
    assert all(item["source_note"] and item["rights_basis"] for item in tasks)

    english_writing = client.get(
        "/api/v1/mini/writing/tasks",
        params={"grade": 1, "subject": "english", "semester": "上册"},
    )
    assert english_writing.status_code == 200
    assert english_writing.json()["items"]
    assert all(item["subject_code"] == "english" for item in english_writing.json()["items"])
    assert all(
        provenance_type(item["rights_basis"]) == PROVENANCE_ORIGINAL
        for item in english_writing.json()["items"]
    )

    exercises = client.get(
        "/api/v1/mini/english/exercises",
        params={"grade": 2, "semester": "上册", "unit_name": "Unit 1"},
    )
    assert exercises.status_code == 200
    exercise_items = exercises.json()["items"]
    assert len(exercise_items) >= 1
    assert all(item["semester"] == "上册" and item["unit_name"] == "Unit 1" for item in exercise_items)
    assert all(item["source_note"] and item["rights_basis"] for item in exercise_items)

    english_generate = client.post(
        "/api/v1/english/generate",
        json={"grade": 1, "item_type": "word", "count": 5, "semester": "上册"},
    )
    assert english_generate.status_code == 200
    generate_items = english_generate.json()["items"]
    assert generate_items
    assert all(item["semester"] == "上册" for item in generate_items)
    assert all(item["source_note"] and item["rights_basis"] for item in generate_items)


def test_all_published_content_has_source_metadata_and_real_gaps_are_honest():
    db = SessionLocal()
    try:
        models = (
            ChineseItem,
            EnglishItem,
            EnglishExercise,
            MathWordProblem,
            ReadingPassage,
            WritingTask,
            CurriculumUnit,
        )
        for model in models:
            rows = db.query(model).filter_by(status="published").all()
            assert rows, model.__name__
            for row in rows:
                assert str(getattr(row, "source_note", "") or "").strip(), (model.__name__, row.id)
                assert str(getattr(row, "rights_basis", "") or "").strip(), (model.__name__, row.id)
                assert is_allowed_provenance(provenance_type(getattr(row, "rights_basis", ""))), (
                    model.__name__,
                    row.id,
                    row.rights_basis,
                )

        chinese_real = db.query(ChineseItem).filter_by(status="published", rights_basis=PROVENANCE_USER).all()
        assert len(chinese_real) >= 500
        math_real = db.query(MathWordProblem).filter_by(status="published", rights_basis=PROVENANCE_USER).all()
        assert len(math_real) >= 450
        assert any(
            row.question_type == "应用题" and row.semester == "上册" and "一年级上册拓展题" in (row.source_note or "")
            for row in math_real
        )
        assert any(row.question_type == "计算练习" for row in math_real)
        assert db.query(MathWordProblem).filter_by(status="published", rights_basis=PROVENANCE_USER, question_type="计算练习").count() >= 450

        # English has no user-provided source material: every published row must be honestly marked original.
        for model in (EnglishItem, EnglishExercise):
            rows = db.query(model).filter_by(status="published").all()
            assert all(provenance_type(row.rights_basis) == PROVENANCE_ORIGINAL for row in rows)
            assert all((row.source_note or "").strip() for row in rows)
            assert sum("原创生成" in (row.source_note or "") for row in rows) >= 60
        english_passages = db.query(ReadingPassage).filter_by(status="published", subject_code="english").all()
        assert english_passages
        assert all(provenance_type(row.rights_basis) == PROVENANCE_ORIGINAL for row in english_passages)
        english_writings = db.query(WritingTask).filter_by(status="published", subject_code="english").all()
        assert english_writings
        assert all(provenance_type(row.rights_basis) == PROVENANCE_ORIGINAL for row in english_writings)
    finally:
        db.close()


def test_seed_curriculum_is_idempotent_and_preserves_real_material():
    db = SessionLocal()
    try:
        before = {
            "chinese": db.query(ChineseItem).count(),
            "english": db.query(EnglishItem).count(),
            "exercises": db.query(EnglishExercise).count(),
            "math": db.query(MathWordProblem).count(),
            "passages": db.query(ReadingPassage).count(),
            "writings": db.query(WritingTask).count(),
            "units": db.query(CurriculumUnit).count(),
        }
        grade2_id = _grade_ids(db)[2]
        real_sample = (
            db.query(ChineseItem)
            .filter_by(status="published", rights_basis=PROVENANCE_USER, item_type="character")
            .filter(ChineseItem.grade_id == grade2_id)
            .order_by(ChineseItem.id)
            .first()
        )
        assert real_sample is not None
        real_snapshot = (real_sample.id, real_sample.content, real_sample.semester, real_sample.unit_name)

        stats = seed_curriculum(db)
        assert stats["units_created"] == 0
        assert stats.get("chinese_created", 0) == 0
        assert stats.get("english_created", 0) == 0
        assert stats.get("english_exercises_created", 0) == 0
        assert stats.get("math_created", 0) == 0
        assert stats.get("chinese_readings_created", 0) == 0
        assert stats.get("english_readings_created", 0) == 0
        assert stats.get("chinese_writing_created", 0) == 0
        assert stats.get("english_writing_created", 0) == 0

        after = {
            "chinese": db.query(ChineseItem).count(),
            "english": db.query(EnglishItem).count(),
            "exercises": db.query(EnglishExercise).count(),
            "math": db.query(MathWordProblem).count(),
            "passages": db.query(ReadingPassage).count(),
            "writings": db.query(WritingTask).count(),
            "units": db.query(CurriculumUnit).count(),
        }
        assert after == before
        real_after = db.query(ChineseItem).filter_by(id=real_snapshot[0]).first()
        assert (real_after.content, real_after.semester, real_after.unit_name) == real_snapshot[1:]
        assert real_after.rights_basis == PROVENANCE_USER
    finally:
        db.close()


def test_math_word_problem_coverage_is_at_least_ten_per_difficulty():
    from app.models.models import MathWordProblem

    db = SessionLocal()
    try:
        grade_ids = _grade_ids(db)
        for grade in range(1, 7):
            for semester in SEMESTERS:
                for difficulty in ("basic", "intermediate", "advanced"):
                    count = (
                        db.query(MathWordProblem)
                        .filter(
                            MathWordProblem.status == "published",
                            MathWordProblem.grade_id == grade_ids[grade],
                            MathWordProblem.semester == semester,
                            MathWordProblem.difficulty == difficulty,
                            MathWordProblem.question_type != "计算练习",
                        )
                        .count()
                    )
                    assert count >= 10, (grade, semester, difficulty, count)
    finally:
        db.close()
