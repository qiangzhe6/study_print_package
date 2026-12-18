from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models.models import EnglishExercise, Grade, ReadingPassage, WritingTask
from app.services.reading_writing_pdf_service import render_reading_pdf, render_writing_pdf
from app.services.english_v11_pdf_service import render_english_exercise_pdf


class FakeQuery:
    def __init__(self, rows):
        self.rows = list(rows)

    def filter_by(self, **criteria):
        self.rows = [row for row in self.rows if all(getattr(row, key, None) == value for key, value in criteria.items())]
        return self

    def filter(self, *_args, **_kwargs):
        return self

    def order_by(self, *_args, **_kwargs):
        return self

    def all(self):
        return self.rows

    def first(self):
        return self.rows[0] if self.rows else None


class FakeSession:
    def __init__(self):
        self.rows = {
            Grade: [Grade(id=3, grade_number=3, display_name="三年级")],
            ReadingPassage: [ReadingPassage(id=1, passage_code="P001", grade_id=3, title="阅读文章", body="这是已发布阅读文章。", status="published", rights_basis="已授权")],
            WritingTask: [WritingTask(id=1, grade_id=3, genre="记叙文", title_or_prompt="写一次难忘的经历", status="published", rights_basis="已授权")],
            EnglishExercise: [EnglishExercise(id=1, grade_id=3, exercise_type="翻译", prompt="Translate the sentence.", answer="翻译句子。", status="published", rights_basis="已授权")],
        }

    def query(self, model):
        return FakeQuery(self.rows.get(model, []))

    def close(self):
        pass


def test_v11_reading_writing_and_english_pdf_renderers():
    assert render_reading_pdf({"title": "阅读文章", "body": "这是已发布阅读文章。"}, [{"question_text": "文章写了什么？", "answer": "已发布内容", "explanation": "依据文章正文"}], "三年级", True).startswith(b"%PDF-")
    assert render_writing_pdf({"title_or_prompt": "写一次难忘的经历", "requirements": "不少于300字", "writing_lines": 20}, "三年级").startswith(b"%PDF-")
    assert render_english_exercise_pdf([{"prompt": "Translate the sentence.", "answer": "翻译句子。", "explanation": None}], "三年级", True).startswith(b"%PDF-")


def test_v11_reading_writing_english_endpoints_only_published():
    db = FakeSession()
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        reading = client.get("/api/v1/mini/reading/passages", params={"grade": 3})
        assert reading.status_code == 200
        assert reading.json()["total"] == 1

        english = client.get("/api/v1/mini/english/exercises", params={"grade": 3})
        assert english.status_code == 200
        assert english.json()["total"] == 1

        writing_draft = client.post("/api/v1/mini/writing/prints", json={"grade": 3, "task_id": 999})
        assert writing_draft.status_code == 404
    finally:
        app.dependency_overrides.clear()
