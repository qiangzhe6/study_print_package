from io import BytesIO

from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.db import get_db
from app.main import app
from app.models.models import (
    ChineseItem,
    EnglishExercise,
    EnglishItem,
    Grade,
    MathWordProblem,
    ReadingPassage,
    ReadingQuestion,
    WritingTask,
)
from app.services.assembly_pdf_service import render_assembly_pdf


def pdf_pages(data: bytes) -> list[str]:
    reader = PdfReader(BytesIO(data))
    return [page.extract_text() or "" for page in reader.pages]


class FakeQuery:
    def __init__(self, rows):
        self.rows = list(rows)

    def filter_by(self, **criteria):
        self.rows = [
            row for row in self.rows
            if all(getattr(row, key, None) == value for key, value in criteria.items())
        ]
        return self

    def all(self):
        return self.rows

    def order_by(self, *args):
        return self

    def first(self):
        return self.rows[0] if self.rows else None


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


def _oral_items():
    return [
        {"operation": "add", "left": 12, "right": 8, "answer": 20, "remainder": 0},
        {"operation": "subtract", "left": 15, "right": 7, "answer": 8, "remainder": 0},
        {"operation": "multiply", "left": 6, "right": 7, "answer": 42, "remainder": 0},
        {"operation": "divide", "left": 24, "right": 4, "answer": 6, "remainder": 0},
        {"operation": "add", "left": 9, "right": 5, "answer": 14, "remainder": 0},
    ]


def _word_payloads():
    return [
        {
            "id": 1,
            "stem": "小明有3个苹果，又买了2个，一共有几个？",
            "answer": "5个",
            "explanation": "3+2=5",
            "options_json": None,
            "difficulty": "basic",
            "knowledge_tags": [],
            "question_type": "应用题",
        },
        {
            "id": 2,
            "stem": "树上有8只鸟，飞走3只，还剩几只？",
            "answer": "5只",
            "explanation": "8-3=5",
            "options_json": None,
            "difficulty": "basic",
            "knowledge_tags": [],
            "question_type": "应用题",
        },
    ]


def test_assembly_merges_math_sections_into_one_paper_with_answers_at_end():
    pdf = render_assembly_pdf(
        "一年级",
        "一年级数学智能组卷",
        "math",
        [
            {"type": "oral", "title": "口算", "items": _oral_items()},
            {"type": "word", "title": "应用题", "items": _word_payloads()},
        ],
        include_answer_sheet=True,
    )
    pages = pdf_pages(pdf)
    assert len(pages) >= 2
    assert "一年级数学智能组卷" in pages[0]
    assert "第一部分 口算（5题）" in pages[0]
    # Sections flow continuously: the second section starts on the same page
    # as the first one instead of being pushed to its own page.
    assert "第二部分 应用题（2题）" in pages[0]
    assert "第 1 页 / 共 2 页" in pages[0]
    # All practice pages come before the answer pages.
    answer_start = next(index for index, page in enumerate(pages) if "参考答案" in page)
    assert answer_start >= 1
    assert all("参考答案" not in page for page in pages[:answer_start])
    answer_text = "\n".join(pages[answer_start:])
    assert "第一部分 口算（5题）参考答案" in answer_text
    assert "第二部分 应用题（2题）参考答案" in answer_text
    assert "答案：5个" in answer_text
    assert "第 2 页 / 共 2 页" in pages[-1]


def test_assembly_merges_chinese_and_english_type_layouts():
    chars = [
        {
            "id": 1,
            "item_type": "character",
            "title": "两",
            "content": "两",
            "pinyin": "liǎng",
            "character_category": "category_1",
            "radical": "一",
            "stroke_count": 7,
            "structure": "独体字",
            "words_json": ["两个", "两人"],
        }
    ]
    words = [
        {"id": 2, "item_type": "word", "title": "看见", "content": "看见", "pinyin": "kàn jiàn"}
    ]
    chinese_pdf = render_assembly_pdf(
        "一年级",
        "一年级语文智能组卷",
        "chinese",
        [
            {"type": "character", "title": "生字", "items": chars},
            {"type": "word", "title": "词语", "items": words},
        ],
    )
    chinese_pages = pdf_pages(chinese_pdf)
    chinese_text = "\n".join(chinese_pages)
    assert "一年级语文智能组卷" in chinese_text
    assert "第一部分 生字（1题）" in chinese_text
    assert "第二部分 词语（1题）" in chinese_text
    # Continuous flow keeps both small sections on the first practice page.
    assert "第一部分 生字（1题）" in chinese_pages[0]
    assert "第二部分 词语（1题）" in chinese_pages[0]
    assert "liǎng" in chinese_text
    assert "kàn jiàn" in chinese_text
    assert "组词：两个、两人" in chinese_text
    assert "参考答案" in chinese_text

    english_words = [
        {
            "id": 1,
            "item_type": "word",
            "english_text": "apple",
            "chinese_meaning": "苹果",
            "phonetic": "ˈæpl",
            "part_of_speech": "n.",
            "example_sentence": "I like apples.",
            "plural_form": "apples",
        }
    ]
    exercises = [
        {
            "id": 1,
            "exercise_type": "单项选择",
            "prompt": "She ___ to school every day. A. go B. goes",
            "answer": "B",
            "explanation": "第三人称单数",
            "difficulty": "basic",
        }
    ]
    english_pdf = render_assembly_pdf(
        "三年级",
        "三年级英语智能组卷",
        "english",
        [
            {"type": "word", "title": "单词", "items": english_words},
            {"type": "exercise", "title": "语法句型", "items": exercises},
        ],
    )
    english_pages = pdf_pages(english_pdf)
    english_text = "\n".join(english_pages)
    assert "三年级英语智能组卷" in english_text
    assert "第一部分 单词（1题）" in english_text
    assert "第二部分 语法句型（1题）" in english_text
    assert "第一部分 单词（1题）" in english_pages[0]
    assert "第二部分 语法句型（1题）" in english_pages[0]
    assert "apple" in english_text
    assert "第三人称单数" in english_text
    assert "参考答案" in english_text


def test_assembly_endpoint_resolves_selected_items_and_rejects_invalid_payloads():
    rows = {
        Grade: [Grade(id=1, grade_number=1, display_name="一年级")],
        MathWordProblem: [
            MathWordProblem(
                id=1,
                grade_id=1,
                stem="小明有3个苹果，又买了2个，一共有几个？",
                answer="5个",
                explanation="3+2=5",
                question_type="应用题",
                difficulty="basic",
                status="published",
            )
        ],
    }
    db = FakeSession(rows)
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        response = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 1,
                "grade_label": "一年级",
                "subject": "math",
                "include_answer_sheet": True,
                "sections": [
                    {"type": "oral", "title": "口算", "items": _oral_items()},
                    {"type": "word", "title": "应用题", "item_ids": [1]},
                ],
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["count"] == 6
        assert [section["count"] for section in body["sections"]] == [5, 1]
        pdf_bytes = app.state.print_jobs[body["id"]][1]
        pages = pdf_pages(pdf_bytes)
        assert "第一部分 口算（5题）" in pages[0]
        assert "第二部分 应用题（1题）" in pages[0]
        assert any("参考答案" in page for page in pages)

        tampered = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 1,
                "subject": "math",
                "sections": [
                    {
                        "type": "oral",
                        "title": "口算",
                        "items": [{"operation": "add", "left": 1, "right": 2, "answer": 99, "remainder": 0}],
                    }
                ],
            },
        )
        assert tampered.status_code == 422

        mismatched = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 1,
                "subject": "chinese",
                "sections": [{"type": "oral", "title": "口算", "items": _oral_items()}],
            },
        )
        assert mismatched.status_code == 422

        empty = client.post(
            "/api/v1/mini/assembly/prints",
            json={"grade": 1, "subject": "math", "sections": []},
        )
        assert empty.status_code == 422

        duplicate = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 1,
                "subject": "math",
                "sections": [
                    {"type": "oral", "items": _oral_items()},
                    {"type": "oral", "items": _oral_items()},
                ],
            },
        )
        assert duplicate.status_code == 422

        missing_word = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 1,
                "subject": "math",
                "sections": [{"type": "word", "item_ids": [999]}],
            },
        )
        assert missing_word.status_code == 404

        no_answers = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 1,
                "grade_label": "一年级",
                "subject": "math",
                "include_answer_sheet": False,
                "sections": [
                    {"type": "oral", "title": "口算", "items": _oral_items()},
                    {"type": "word", "title": "应用题", "item_ids": [1]},
                ],
            },
        )
        assert no_answers.status_code == 200
        no_answer_pages = pdf_pages(app.state.print_jobs[no_answers.json()["id"]][1])
        assert len(no_answer_pages) == 1
        assert "第一部分 口算（5题）" in no_answer_pages[0]
        assert "第二部分 应用题（1题）" in no_answer_pages[0]
        assert all("参考答案" not in page for page in no_answer_pages)
    finally:
        app.dependency_overrides.clear()


def test_assembly_endpoint_merges_chinese_and_english_sections_without_answers():
    from types import SimpleNamespace

    rows = {
        Grade: [Grade(id=3, grade_number=3, display_name="三年级")],
        ChineseItem: [
            SimpleNamespace(
                id=11,
                item_type="character",
                title="晨",
                lesson_name="第一课",
                content="晨",
                pinyin="chén",
                annotation=None,
                character_category="category_1",
                radical="日",
                stroke_count=11,
                structure="上下结构",
                stroke_order=None,
                words_json=["早晨", "清晨"],
                semester="上册",
                unit_name="第一单元",
                dictation_prompt=None,
                memorize_scope=None,
                prompt_mode=None,
                source_note=None,
                rights_basis="原创",
                status="published",
                grade_id=3,
            ),
            SimpleNamespace(
                id=12,
                item_type="word",
                title="鲜艳",
                lesson_name="第一课",
                content="鲜艳",
                pinyin="xiān yàn",
                annotation=None,
                character_category=None,
                radical=None,
                stroke_count=None,
                structure=None,
                stroke_order=None,
                words_json=None,
                semester="上册",
                unit_name="第一单元",
                dictation_prompt=None,
                memorize_scope=None,
                prompt_mode=None,
                source_note=None,
                rights_basis="原创",
                status="published",
                grade_id=3,
            ),
        ],
        EnglishItem: [
            SimpleNamespace(
                id=21,
                item_type="word",
                english_text="schoolbag",
                chinese_meaning="书包",
                phonetic="ˈskuːlbæɡ",
                part_of_speech="n.",
                example_sentence="My schoolbag is heavy.",
                plural_form="schoolbags",
                past_form=None,
                semester="上册",
                unit_name="Unit 1",
                source_note=None,
                rights_basis="原创",
                status="published",
                grade_id=3,
            ),
            SimpleNamespace(
                id=22,
                item_type="phrase",
                english_text="in the classroom",
                chinese_meaning="在教室里",
                phonetic=None,
                part_of_speech=None,
                example_sentence=None,
                plural_form=None,
                past_form=None,
                semester="上册",
                unit_name="Unit 1",
                source_note=None,
                rights_basis="原创",
                status="published",
                grade_id=3,
            ),
        ],
        EnglishExercise: [
            SimpleNamespace(
                id=31,
                prompt="“去上学”用英语怎么说？ A. go to school  B. have breakfast",
                answer="A. go to school",
                explanation="固定短语",
                exercise_type="单项选择",
                difficulty="basic",
                semester="上册",
                unit_name="Unit 1",
                source_note=None,
                rights_basis="原创",
                status="published",
                grade_id=3,
            )
        ],
    }
    db = FakeSession(rows)
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        chinese = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 3,
                "grade_label": "三年级",
                "subject": "chinese",
                "include_answer_sheet": False,
                "sections": [
                    {"type": "character", "title": "生字", "item_ids": [11]},
                    {"type": "word", "title": "词语", "item_ids": [12]},
                ],
            },
        )
        assert chinese.status_code == 200
        chinese_body = chinese.json()
        assert chinese_body["count"] == 2
        chinese_pages = pdf_pages(app.state.print_jobs[chinese_body["id"]][1])
        chinese_text = "\n".join(chinese_pages)
        assert "三年级语文智能组卷" in chinese_text
        assert "第一部分 生字（1题）" in chinese_pages[0]
        assert "第二部分 词语（1题）" in chinese_pages[0]
        assert "晨" in chinese_text
        assert "xiān yàn" in chinese_text
        assert "参考答案" not in chinese_text

        english = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 3,
                "grade_label": "三年级",
                "subject": "english",
                "include_answer_sheet": True,
                "sections": [
                    {"type": "word", "title": "单词", "item_ids": [21]},
                    {"type": "exercise", "title": "语法句型", "item_ids": [31]},
                ],
            },
        )
        assert english.status_code == 200
        english_body = english.json()
        assert english_body["count"] == 2
        english_pages = pdf_pages(app.state.print_jobs[english_body["id"]][1])
        english_text = "\n".join(english_pages)
        assert "三年级英语智能组卷" in english_text
        assert "第一部分 单词（1题）" in english_pages[0]
        assert "第二部分 语法句型（1题）" in english_pages[0]
        assert "schoolbag" in english_text
        answer_start = next(index for index, page in enumerate(english_pages) if "参考答案" in page)
        assert all("参考答案" not in page for page in english_pages[:answer_start])
        assert all("参考答案" in page for page in english_pages[answer_start:])

        wrong_type = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 3,
                "subject": "english",
                "sections": [{"type": "word", "item_ids": [22]}],
            },
        )
        assert wrong_type.status_code == 422
    finally:
        app.dependency_overrides.clear()



def _reading_entries():
    chinese_entry = {
        "passage": {
            "title": "秋天的校园",
            "body": "秋天到了，校园里的树叶黄了。",
            "genre": "写景",
            "semester": "上册",
            "unit_name": "第一单元",
            "subject_code": "chinese",
        },
        "questions": [
            {
                "question_no": 1,
                "question_type": "选择",
                "question_text": "短文中的树叶是什么颜色？",
                "options_json": ["黄色", "绿色"],
                "answer": "A",
                "explanation": "文中说树叶黄了",
                "points": 2,
            }
        ],
    }
    english_entry = {
        "passage": {
            "title": "My School Day",
            "body": "I go to school at seven every morning.",
            "genre": "记叙文",
            "semester": "上册",
            "unit_name": "Unit 1",
            "subject_code": "english",
        },
        "questions": [
            {
                "question_no": 1,
                "question_type": "Choice",
                "question_text": "When does the writer go to school?",
                "options_json": ["At six.", "At seven."],
                "answer": "B",
                "explanation": "The passage says at seven.",
                "points": 2,
            }
        ],
    }
    return chinese_entry, english_entry


def test_assembly_flows_chinese_reading_and_writing_after_practice_sections():
    chinese_entry, _english_entry = _reading_entries()
    character = {
        "id": 1,
        "item_type": "character",
        "title": "秋",
        "content": "秋",
        "pinyin": "qiū",
        "character_category": "category_1",
        "words_json": ["秋天", "秋风"],
    }
    writing = {
        "title_or_prompt": "我的好朋友",
        "genre": "写人",
        "requirements": "写清楚外貌和一件小事。",
        "writing_lines": 8,
        "subject_code": "chinese",
    }
    pdf = render_assembly_pdf(
        "三年级",
        "三年级语文智能组卷",
        "chinese",
        [
            {"type": "character", "title": "生字", "items": [character]},
            {"type": "reading", "title": "阅读理解", "items": [chinese_entry]},
            {"type": "writing", "title": "作文", "items": [writing]},
        ],
        include_answer_sheet=True,
    )
    pages = pdf_pages(pdf)
    page_one = pages[0]
    assert "第一部分 生字（1题）" in page_one
    assert "第二部分 阅读理解（1题）" in page_one
    assert "第三部分 作文（1题）" in page_one
    assert "秋天的校园" in page_one
    assert "短文中的树叶是什么颜色" in page_one
    assert "我的好朋友" in page_one
    answer_start = next(index for index, page in enumerate(pages) if "参考答案" in page)
    assert answer_start >= 1
    answer_text = "\n".join(pages[answer_start:])
    assert "第二部分 阅读理解（1题）参考答案" in answer_text
    assert "答案：A" in answer_text
    assert "解析：文中说树叶黄了" in answer_text
    assert "第三部分 作文" not in answer_text


def test_assembly_flows_english_reading_and_writing_sections():
    _chinese_entry, english_entry = _reading_entries()
    writing = {
        "title_or_prompt": "My Family",
        "genre": "英语写作",
        "requirements": "Write about your family.",
        "writing_lines": 8,
        "subject_code": "english",
    }
    pdf = render_assembly_pdf(
        "四年级",
        "四年级英语智能组卷",
        "english",
        [
            {"type": "reading", "title": "阅读理解", "items": [english_entry]},
            {"type": "writing", "title": "作文", "items": [writing]},
        ],
        include_answer_sheet=True,
    )
    pages = pdf_pages(pdf)
    page_one = pages[0]
    assert "第一部分 阅读理解（1题）" in page_one
    assert "第二部分 作文（1题）" in page_one
    assert "My School Day" in page_one
    assert "When does the writer go to school" in page_one
    assert "My Family" in page_one
    answer_start = next(index for index, page in enumerate(pages) if "参考答案" in page)
    answer_text = "\n".join(pages[answer_start:])
    assert "第一部分 阅读理解（1题）参考答案" in answer_text
    assert "答案：B" in answer_text
    assert "第二部分 作文" not in answer_text


def test_assembly_endpoint_resolves_reading_and_writing_sections():
    from types import SimpleNamespace

    rows = {
        Grade: [Grade(id=3, grade_number=3, display_name="三年级")],
        ReadingPassage: [
            SimpleNamespace(
                id=41,
                title="秋天的校园",
                body="秋天到了，校园里的树叶黄了。",
                genre="写景",
                semester="上册",
                unit_name="第一单元",
                subject_code="chinese",
                source_note=None,
                rights_basis="原创",
                status="published",
                grade_id=3,
            ),
            SimpleNamespace(
                id=42,
                title="My School Day",
                body="I go to school at seven every morning.",
                genre="记叙文",
                semester="上册",
                unit_name="Unit 1",
                subject_code="english",
                source_note=None,
                rights_basis="原创",
                status="published",
                grade_id=3,
            ),
        ],
        ReadingQuestion: [
            SimpleNamespace(
                id=1,
                passage_id=41,
                question_no=1,
                question_type="选择",
                question_text="短文中的树叶是什么颜色？",
                options_json=["黄色", "绿色"],
                answer="A",
                explanation="文中说树叶黄了",
                points=2,
                status="published",
            ),
            SimpleNamespace(
                id=2,
                passage_id=42,
                question_no=1,
                question_type="Choice",
                question_text="When does the writer go to school?",
                options_json=["At six.", "At seven."],
                answer="B",
                explanation="The passage says at seven.",
                points=2,
                status="published",
            ),
        ],
        WritingTask: [
            SimpleNamespace(
                id=51,
                title_or_prompt="我的好朋友",
                genre="写人",
                requirements="写清楚外貌和一件小事。",
                suggested_length="300字",
                writing_lines=8,
                outline_tips=None,
                picture_prompt=None,
                subject_code="chinese",
                semester="上册",
                unit_name="第一单元",
                source_note=None,
                rights_basis="原创",
                status="published",
                grade_id=3,
            ),
            SimpleNamespace(
                id=52,
                title_or_prompt="My Family",
                genre="英语写作",
                requirements="Write about your family.",
                suggested_length="60词",
                writing_lines=8,
                outline_tips=None,
                picture_prompt=None,
                subject_code="english",
                semester="上册",
                unit_name="Unit 1",
                source_note=None,
                rights_basis="原创",
                status="published",
                grade_id=3,
            ),
        ],
    }
    db = FakeSession(rows)
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        chinese = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 3,
                "grade_label": "三年级",
                "subject": "chinese",
                "include_answer_sheet": True,
                "sections": [
                    {"type": "reading", "title": "阅读理解", "item_ids": [41]},
                    {"type": "writing", "title": "作文", "item_ids": [51]},
                ],
            },
        )
        assert chinese.status_code == 200
        body = chinese.json()
        assert body["count"] == 2
        assert [section["type"] for section in body["sections"]] == ["reading", "writing"]
        pages = pdf_pages(app.state.print_jobs[body["id"]][1])
        assert "第一部分 阅读理解（1题）" in pages[0]
        assert "第二部分 作文（1题）" in pages[0]
        assert "秋天的校园" in pages[0]
        assert "我的好朋友" in pages[0]
        answer_start = next(index for index, page in enumerate(pages) if "参考答案" in page)
        answer_text = "\n".join(pages[answer_start:])
        assert "答案：A" in answer_text
        assert "第二部分 作文" not in answer_text

        english = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 3,
                "grade_label": "三年级",
                "subject": "english",
                "include_answer_sheet": False,
                "sections": [
                    {"type": "reading", "title": "阅读理解", "item_ids": [42]},
                    {"type": "writing", "title": "作文", "item_ids": [52]},
                ],
            },
        )
        assert english.status_code == 200
        english_pages = pdf_pages(app.state.print_jobs[english.json()["id"]][1])
        assert "第一部分 阅读理解（1题）" in english_pages[0]
        assert "第二部分 作文（1题）" in english_pages[0]
        assert "My School Day" in english_pages[0]
        assert "My Family" in english_pages[0]
        assert all("参考答案" not in page for page in english_pages)

        wrong_reading = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 3,
                "subject": "chinese",
                "sections": [{"type": "reading", "item_ids": [42]}],
            },
        )
        assert wrong_reading.status_code == 422

        wrong_writing = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 3,
                "subject": "english",
                "sections": [{"type": "writing", "item_ids": [51]}],
            },
        )
        assert wrong_writing.status_code == 422

        missing_reading = client.post(
            "/api/v1/mini/assembly/prints",
            json={
                "grade": 3,
                "subject": "chinese",
                "sections": [{"type": "reading", "item_ids": [999]}],
            },
        )
        assert missing_reading.status_code == 404
    finally:
        app.dependency_overrides.clear()
