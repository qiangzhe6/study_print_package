from io import BytesIO

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.curriculum import supplemental
from app.curriculum.outline import SEMESTERS, chinese_unit_count, english_unit_count, semester_key
from app.db import get_db
from app.main import app
from app.models.models import (
    ChineseItem,
    EnglishExercise,
    EnglishItem,
    Grade,
    ReadingPassage,
    ReadingQuestion,
    WritingTask,
)
from app.services.chinese_pdf_service import render_chinese_pdf
from app.services.english_pdf_service import render_english_pdf
from app.services.reading_writing_pdf_service import (
    render_reading_batch_pdf,
    render_writing_batch_pdf,
)


def pdf_text(data: bytes) -> str:
    reader = PdfReader(BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def page_count(data: bytes) -> int:
    return len(PdfReader(BytesIO(data)).pages)


class FakeQuery:
    def __init__(self, rows):
        self.rows = list(rows)

    def filter_by(self, **criteria):
        self.rows = [
            row for row in self.rows
            if all(getattr(row, key, None) == value for key, value in criteria.items())
        ]
        return self

    def filter(self, *_args, **_kwargs):
        return self

    def order_by(self, *_args, **_kwargs):
        self.rows = sorted(self.rows, key=lambda row: getattr(row, "id", 0))
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, rows):
        self.rows = rows
        self.added = []

    def query(self, model):
        return FakeQuery(self.rows.get(model, []))

    def add(self, row):
        self.added.append(row)

    def commit(self):
        pass

    def close(self):
        pass


def test_chinese_and_english_generate_return_all_scoped_items():
    rows = {
        Grade: [Grade(id=1, grade_number=1, display_name="一年级")],
        ChineseItem: [
            ChineseItem(id=i, item_type="character", grade_id=1, title=f"字{i}", content=f"字{i}", status="published")
            for i in range(1, 5)
        ],
        EnglishItem: [
            EnglishItem(id=i, item_type="word", grade_id=1, english_text=f"word{i}", status="published")
            for i in range(1, 4)
        ],
    }
    db = FakeSession(rows)
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        chinese = client.post("/api/v1/chinese/generate", json={"grade": 1, "item_type": "character", "count": 1})
        assert chinese.status_code == 200
        assert len(chinese.json()["items"]) == 4
        assert chinese.json()["requested_count"] == 1

        english = client.post("/api/v1/english/generate", json={"grade": 1, "item_type": "word", "count": 1})
        assert english.status_code == 200
        assert len(english.json()["items"]) == 3
        assert english.json()["items"][0]["english_text"] == "word1"
    finally:
        app.dependency_overrides.clear()


def test_chinese_print_forwards_repetitions_and_expands_pages():
    item = {"id": 1, "item_type": "character", "title": "两", "content": "两", "pinyin": "liǎng", "words_json": ["两个"]}
    base = render_chinese_pdf([item], "二年级", True, template_mode="tianzige", repetitions=1)
    repeated = render_chinese_pdf([item], "二年级", True, template_mode="tianzige", repetitions=9)
    assert page_count(base) == 2  # 1 practice page + 1 answer page
    assert page_count(repeated) == 3  # ceil(9/8)=2 practice pages + 1 answer page
    assert "字帖参考与组词" in pdf_text(repeated)

    db = FakeSession({
        Grade: [Grade(id=1, grade_number=1, display_name="一年级")],
        ChineseItem: [
            ChineseItem(id=1, item_type="character", grade_id=1, title="一", content="一", status="published")
        ],
    })
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        response = client.post(
            "/api/v1/chinese/prints",
            json={"grade": 1, "item_ids": [1], "repetitions": 3, "template_mode": "tianzige"},
        )
        assert response.status_code == 200
        invalid = client.post(
            "/api/v1/chinese/prints",
            json={"grade": 1, "item_ids": [1], "repetitions": 11},
        )
        assert invalid.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_english_print_forwards_repetitions_and_expands_pages():
    item = {
        "id": 1,
        "item_type": "word",
        "english_text": "apple",
        "chinese_meaning": "苹果",
        "phonetic": "ˈæpl",
    }
    base = render_english_pdf([item] * 6, "三年级", True, template_mode="four_line", repetitions=1)
    repeated = render_english_pdf([item] * 6, "三年级", True, template_mode="four_line", repetitions=4)
    assert page_count(repeated) > page_count(base)
    assert "apple" in pdf_text(repeated)

    db = FakeSession({
        Grade: [Grade(id=3, grade_number=3, display_name="三年级")],
        EnglishItem: [
            EnglishItem(id=1, item_type="word", grade_id=3, english_text="apple", status="published")
        ],
    })
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        response = client.post(
            "/api/v1/english/prints",
            json={"grade": 3, "item_ids": [1], "repetitions": 2, "template_mode": "four_line"},
        )
        assert response.status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_reading_and_writing_batch_renderers_support_multiple_items():
    entries = [
        {
            "passage": {"title": "春天的早晨", "genre": "记叙文", "body": "早晨，我推开窗户，看见小草变绿了。"},
            "questions": [{"question_text": "小草有什么变化？", "answer": "小草变绿了。", "question_type": "简答题"}],
        },
        {
            "passage": {"title": "秋天的果园", "genre": "写景", "body": "秋天到了，果园里的苹果红了。"},
            "questions": [{"question_text": "果园里什么红了？", "answer": "苹果红了。", "question_type": "简答题"}],
        },
    ]
    text = pdf_text(render_reading_batch_pdf(entries, "三年级", True, subject_code="chinese"))
    assert "春天的早晨" in text
    assert "秋天的果园" in text
    assert "阅读理解参考答案" in text

    tasks = [
        {"title_or_prompt": "写一次难忘的经历", "genre": "记叙文", "subject_code": "chinese", "writing_lines": 20},
        {"title_or_prompt": "我喜欢的植物", "genre": "看图写话", "subject_code": "chinese", "writing_lines": 16},
    ]
    writing_pdf = render_writing_batch_pdf(tasks, "三年级", subject_code="chinese")
    writing_text = pdf_text(writing_pdf)
    assert "写一次难忘的经历" in writing_text
    assert "我喜欢的植物" in writing_text
    assert page_count(writing_pdf) == 2


def test_reading_and_writing_direct_print_endpoints_select_count_items():
    db = FakeSession({
        Grade: [Grade(id=3, grade_number=3, display_name="三年级")],
        ReadingPassage: [
            ReadingPassage(
                id=i,
                passage_code=f"P{i}",
                grade_id=3,
                title=f"语文阅读{i}",
                body=f"这是语文阅读短文{i}。",
                subject_code="chinese",
                semester="上册",
                status="published",
            )
            for i in range(1, 4)
        ] + [
            ReadingPassage(
                id=10,
                passage_code="PE1",
                grade_id=3,
                title="English Passage",
                body="This is an English passage.",
                subject_code="english",
                semester="上册",
                status="published",
            )
        ],
        ReadingQuestion: [
            ReadingQuestion(id=1, passage_id=1, question_no=1, question_type="简答题", question_text="短文写了什么？", answer="语文阅读")
        ],
        WritingTask: [
            WritingTask(id=i, grade_id=3, subject_code="chinese", semester="上册", genre="记叙文", title_or_prompt=f"作文题{i}", status="published")
            for i in range(1, 4)
        ] + [
            WritingTask(id=10, grade_id=3, subject_code="english", semester="上册", genre="英语写作", title_or_prompt="My Family", status="published")
        ],
    })
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        reading = client.post(
            "/api/v1/mini/reading/prints",
            json={"grade": 3, "subject": "chinese", "semester": "上册", "count": 2, "include_answer_sheet": True},
        )
        assert reading.status_code == 200
        assert reading.json()["count"] == 2
        assert len(reading.json()["passage_ids"]) == 2

        writing = client.post(
            "/api/v1/mini/writing/prints",
            json={"grade": 3, "subject": "chinese", "semester": "上册", "count": 2},
        )
        assert writing.status_code == 200
        assert writing.json()["count"] == 2
        assert len(writing.json()["task_ids"]) == 2

        english = client.post(
            "/api/v1/mini/writing/prints",
            json={"grade": 3, "subject": "english", "semester": "上册", "count": 3},
        )
        assert english.status_code == 200
        assert english.json()["count"] == 1
        assert english.json()["task_ids"] == [10]
    finally:
        app.dependency_overrides.clear()


def _exercise_db():
    rows = []
    next_id = 1
    for exercise_type in ("单项选择", "填空题", "连词成句"):
        for index in range(4):
            rows.append(
                EnglishExercise(
                    id=next_id,
                    grade_id=3,
                    semester="上册",
                    unit_name="Unit 1",
                    exercise_type=exercise_type,
                    prompt=f"{exercise_type}题{index}",
                    answer="A",
                    difficulty="basic",
                    status="published",
                )
            )
            next_id += 1
    return FakeSession({
        Grade: [Grade(id=3, grade_number=3, display_name="三年级")],
        EnglishExercise: rows,
    })


def test_english_exercise_direct_selection_rules():
    db = _exercise_db()
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        base = {"grade": 3, "semester": "上册", "unit_name": "Unit 1"}

        exact = client.post("/api/v1/mini/english/exercise-selection", json={**base, "count": 3})
        assert exact.status_code == 200
        assert exact.json()["count"] == 3
        assert len(exact.json()["exercise_types"]) == 3
        assert len({item["exercise_type"] for item in exact.json()["items"]}) == 3

        fewer = client.post("/api/v1/mini/english/exercise-selection", json={**base, "count": 2})
        assert fewer.status_code == 200
        assert fewer.json()["count"] == 2
        assert len({item["exercise_type"] for item in fewer.json()["items"]}) == 2

        more = client.post("/api/v1/mini/english/exercise-selection", json={**base, "count": 5})
        assert more.status_code == 200
        items = more.json()["items"]
        assert len(items) == 5
        assert len({item["exercise_type"] for item in items}) == 3
        assert len({item["prompt"] for item in items}) == 5

        all_items = client.post("/api/v1/mini/english/exercise-selection", json={**base, "count": 20})
        assert all_items.json()["count"] == 12

        # Preview selection and direct print use the same deterministic rule.
        printed = client.post(
            "/api/v1/mini/english/prints",
            json={**base, "count": 5, "include_answer_sheet": True},
        )
        assert printed.status_code == 200
        assert printed.json()["count"] == 5
        assert len({item_id for item_id in printed.json()["item_ids"]}) == 5
    finally:
        app.dependency_overrides.clear()


def test_english_exercise_legacy_item_ids_still_work():
    db = _exercise_db()
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        response = client.post(
            "/api/v1/mini/english/prints",
            json={"grade": 3, "item_ids": [1, 2], "include_answer_sheet": False},
        )
        assert response.status_code == 200
        assert response.json()["count"] == 2
    finally:
        app.dependency_overrides.clear()


def test_supplemental_generators_meet_minimums():
    for grade in range(1, 7):
        for semester in SEMESTERS:
            key = semester_key(grade, semester)
            # Reading: slot 0..8 gives 9 supplementary passages per grade/semester.
            chinese_titles = {supplemental.chinese_reading_supplement(slot, grade, semester)["title"] for slot in range(9)}
            english_titles = {supplemental.english_reading_supplement(slot, grade, semester)["title"] for slot in range(9)}
            assert len(chinese_titles) == 9
            assert len(english_titles) == 9
            # Writing: slot 0..7 gives 8 supplementary tasks per grade/semester.
            chinese_writing = {supplemental.chinese_writing_supplement(slot, grade, semester)[1] for slot in range(8)}
            english_writing = {supplemental.english_writing_supplement(slot, grade, semester)["title"] for slot in range(8)}
            assert len(chinese_writing) == 8
            assert len(english_writing) == 8
            # English exercises: 10 distinct prompts per unit/type.
            for unit_index in range(1, english_unit_count(grade, semester) + 1):
                for exercise_type in supplemental.CORE_EXERCISE_TYPES:
                    prompts = {
                        supplemental.english_exercise_supplement(key, exercise_type, unit_index, seq)["prompt"]
                        for seq in range(10)
                    }
                    assert len(prompts) == 10
            assert chinese_unit_count(grade, semester) >= 6
