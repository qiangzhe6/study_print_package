import io

from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models.models import Grade, MathWordProblem
from app.parsers.v11_parsers import parse_math_word_problem_xlsx
from app.services.math_word_pdf_service import render_math_word_pdf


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

    def limit(self, *_args, **_kwargs):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self):
        self.grades = [Grade(id=3, grade_number=3, display_name="三年级")]
        self.items = [MathWordProblem(id=1, grade_id=3, question_type="选择题", stem="一个数加 3 等于 8，这个数是多少？", answer="A", explanation="由 8-3 得到 5。", options_json=["A. 5", "B. 6", "C. 7"], knowledge_tags=["加减法"], status="published")]

    def query(self, model):
        return FakeQuery(self.grades if model is Grade else self.items)

    def close(self):
        pass


def test_v11_template_parser_accepts_standard_headers(tmp_path):
    import openpyxl

    path = tmp_path / "math.xlsx"
    workbook = openpyxl.Workbook()
    sheet = workbook.active
    sheet.title = "数学应用题"
    sheet.append(["sort_order", "grade", "semester", "unit", "knowledge_tags", "difficulty", "question_type", "stem", "answer", "explanation", "options_json", "source_note"])
    sheet.append([1, 3, "上册", "第一单元", "加减法", "基础", "选择题", "1+1=?", "A", "2", '["A. 2","B. 3"]', "模板示例"])
    workbook.save(path)
    records = parse_math_word_problem_xlsx(path.read_bytes())
    assert len(records) == 1
    assert records[0]["stem"] == "1+1=?"


def test_v11_math_word_pdf_supports_choice_and_answer_page():
    pdf = render_math_word_pdf([{
        "stem": "一个数加 3 等于 8，这个数是多少？",
        "answer": "A. 5",
        "explanation": "由 8-3 得到 5。",
        "options_json": ["A. 5", "B. 6", "C. 7"],
    }], "三年级", "choice", True)
    assert pdf.startswith(b"%PDF-")


def test_mini_catalog_and_word_problem_content_only_published():
    db = FakeSession()
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        catalog = client.get("/api/v1/mini/catalog")
        assert catalog.status_code == 200
        assert any(item["code"] == "word_problem" for item in catalog.json()["content_types"])

        content = client.get("/api/v1/mini/content", params={"subject": "math", "grade": 3, "limit": 10})
        assert content.status_code == 200
        assert content.json()["total"] == 1
        assert content.json()["items"][0]["answer"] == "A"

        draft = client.post("/api/v1/mini/math/word-problems/generate", json={"grade": 3, "count": 10})
        assert draft.status_code == 200
        assert len(draft.json()["items"]) == 1
    finally:
        app.dependency_overrides.clear()
