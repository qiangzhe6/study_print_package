from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.db import get_db
from app.main import app
from app.models.models import ChineseItem, EnglishItem, Grade
from app.services.chinese_pdf_service import render_chinese_pdf
from app.services.english_pdf_service import render_english_pdf
from app.services.math_word_pdf_service import render_math_word_pdf
from app.services.reading_writing_pdf_service import render_reading_pdf, render_writing_pdf


def pdf_text(data: bytes) -> str:
    reader = PdfReader(BytesIO(data))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def character_item(**overrides):
    payload = {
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
    payload.update(overrides)
    return payload


def test_chinese_auto_mode_selects_layout_by_item_type():
    text = pdf_text(render_chinese_pdf([character_item()], "二年级", True))
    assert "田字格字帖" in text
    assert "一类字" in text
    assert "两个、两人" in text
    assert "字帖参考与组词" in text
    assert "书写：☆☆☆☆☆" in text
    assert "年级：____年____班" in text

    words = [{"id": 2, "item_type": "word", "title": "看见", "content": "看见", "pinyin": "kàn jiàn"}]
    practice_word_text = pdf_text(render_chinese_pdf(words, "二年级", False))
    assert "见" not in practice_word_text
    word_text = pdf_text(render_chinese_pdf(words, "二年级", True))
    assert "看拼音写词语" in word_text
    assert "看拼音写词语参考答案" in word_text
    assert "见" in word_text

    poem = {
        "id": 3,
        "item_type": "poem",
        "title": "梅花",
        "content": "墙角数枝梅，\n凌寒独自开。",
        "annotation": "（宋）王安石\n注释：凌寒：冒着严寒。\n译文：墙角有几枝梅花。",
    }
    poem_text = pdf_text(render_chinese_pdf([poem], "二年级", True))
    assert "古诗文积累与运用" in poem_text
    assert "默写填空" in poem_text
    assert "古诗文参考答案" in poem_text
    assert "字词释义" in poem_text

    article = {"id": 4, "item_type": "article", "title": "小蝌蚪找妈妈", "content": "课文内容"}
    article_text = pdf_text(render_chinese_pdf([article], "二年级", True))
    assert "课文积累与默写" in article_text
    assert "课文积累参考" in article_text


def test_chinese_explicit_mode_and_legacy_signature():
    items = [character_item()]
    assert "田字格字帖" in pdf_text(render_chinese_pdf(items, "二年级", True, template_mode="tianzige"))
    assert "看拼音写词语" in pdf_text(render_chinese_pdf(items, "二年级", False, template_mode="pinyin_words"))
    assert "语文练习" in pdf_text(render_chinese_pdf(items, "二年级", False, "standard"))
    # 未知模式回退到按题型自动选择
    assert "田字格字帖" in pdf_text(render_chinese_pdf(items, "二年级", False, "unknown"))


def test_english_layout_modes():
    items = [
        {
            "id": 1,
            "item_type": "word",
            "english_text": "apple",
            "chinese_meaning": "苹果",
            "phonetic": "ˈæpl",
            "part_of_speech": "n.",
            "plural_form": "apples",
            "example_sentence": "I like apples.",
        },
        {"id": 2, "item_type": "sentence", "english_text": "I like reading books.", "chinese_meaning": "我喜欢读书。"},
        {"id": 3, "item_type": "phrase", "english_text": "good morning", "chinese_meaning": "早上好"},
    ]
    four_line = pdf_text(render_english_pdf(items, "三年级", True, template_mode="four_line"))
    assert "四线三格书写练习" in four_line
    assert "apple" in four_line
    assert "苹果" in four_line
    assert "/ˈæpl/" in four_line
    assert "复数：apples" in four_line
    assert "I like reading books." in four_line
    assert "词汇与句型参考" in four_line
    # 单词：示范 + 描红 + 独立书写三行；短语/句子：中英混合方向
    assert four_line.count("apple") >= 3
    assert "中文：" in four_line
    assert "早上好" in four_line
    assert "[短语]" in four_line
    assert "[句子]" in four_line

    exam = pdf_text(render_english_pdf(items, "三年级", True, template_mode="exam"))
    assert "词句默写检测卷" in exam
    assert "班级" in exam
    assert "检测卷参考答案" in exam

    standard = pdf_text(render_english_pdf(items, "三年级", False, template_mode="standard"))
    assert "英语练习" in standard
    assert "参考内容" not in standard


def test_math_word_problem_exam_choice_and_blank_styles():
    word_items = [
        {
            "id": 1,
            "stem": "小明有 5 支铅笔，又买了 3 支，现在一共有多少支铅笔？",
            "answer": "5+3=8（支）",
            "explanation": "求一共有多少，用加法计算。",
            "knowledge_tags": ["加法"],
        }
    ]
    exam = pdf_text(render_math_word_pdf(word_items, "一年级", "exam", True))
    assert "应用题专项练习" in exam
    assert "班级" in exam
    assert "解：" in exam
    assert "参考答案与解析" in exam
    assert "5+3=8（支）" in exam

    blank = pdf_text(render_math_word_pdf(word_items, "一年级", "blank", False))
    assert "参考答案" not in blank
    assert "解：" not in blank

    choice = pdf_text(
        render_math_word_pdf(
            [
                {
                    "stem": "一个数加 3 等于 8，这个数是多少？",
                    "answer": "A",
                    "explanation": "8-3=5。",
                    "options_json": ["A. 5", "B. 6", "C. 7", "D. 8"],
                }
            ],
            "一年级",
            "choice",
            True,
        )
    )
    assert "选择题" in choice
    assert "A. 5" in choice
    assert "B. 6" in choice
    assert "选择题" in pdf_text(render_math_word_pdf(word_items, "一年级", "choice", False))


def test_math_calculation_items_use_calculation_headings():
    calc_items = [
        {
            "stem": "26 ÷ 2 =",
            "answer": "13",
            "question_type": "计算练习",
            "explanation": "把 26 平均分成 2 份，每份是 13。",
        },
        {
            "stem": "57 × 9 =",
            "answer": "513",
            "question_type": "计算练习",
            "explanation": "57×9=513。",
        },
    ]
    text = pdf_text(render_math_word_pdf(calc_items, "三年级", "standard", True))
    assert "计算练习" in text
    assert "计算练习参考答案与解析" in text
    assert "应用题" not in text
    assert "得数：" in text
    assert "26 ÷ 2 =" in text
    assert "13" in text


def test_reading_comprehension_layouts_chinese_and_english():
    passage = {
        "title": "春天的校园",
        "body": "春天来了，校园里的小草悄悄地从泥土里钻出来。\n下课了，同学们在操场上快乐地做游戏。",
        "genre": "写景散文",
    }
    questions = [
        {
            "question_type": "选择题",
            "question_text": "短文主要写了什么季节的校园？",
            "options_json": ["A. 春天", "B. 夏天", "C. 秋天", "D. 冬天"],
            "answer": "A",
            "explanation": "开头点明春天来了。",
            "points": 3,
        },
        {
            "question_type": "简答题",
            "question_text": "下课了，同学们在操场上做什么？",
            "options_json": None,
            "answer": "快乐地做游戏。",
            "points": 4,
        },
    ]
    chinese = pdf_text(render_reading_pdf(passage, questions, "三年级", True))
    assert "阅读理解练习" in chinese
    assert "春天的校园" in chinese
    assert "A. 春天" in chinese
    assert "阅读理解参考答案" in chinese
    assert "开头点明春天来了" in chinese

    english = pdf_text(
        render_reading_pdf(
            {"title": "My Day", "body": "I get up at six.", "genre": "日常生活"},
            [
                {
                    "question_type": "选择题",
                    "question_text": "When does the writer get up?",
                    "options_json": ["A. At six.", "B. At seven."],
                    "answer": "A",
                    "points": 2,
                }
            ],
            "三年级",
            True,
            subject_code="english",
        )
    )
    assert "英语 · 阅读理解练习" in english
    assert "My Day" in english
    assert "At six." in english


def test_writing_layouts_chinese_grid_and_english_four_line():
    chinese = pdf_text(
        render_writing_pdf(
            {
                "title_or_prompt": "看图写话：下雨了",
                "genre": "看图写话",
                "requirements": "语句通顺，标点正确",
                "picture_prompt": "下雨了，小兔和小猫共撑一把伞。",
                "writing_lines": 12,
            },
            "二年级",
        )
    )
    assert "语文 · 作文练习" in chinese
    assert "看图提示：下雨了" in chinese

    english = pdf_text(
        render_writing_pdf(
            {
                "title_or_prompt": "Write about your family.",
                "genre": "句子仿写",
                "subject_code": "english",
                "requirements": "不少于 5 句话",
                "writing_lines": 8,
            },
            "三年级",
        )
    )
    assert "英语 · 写作练习" in english
    assert "Write about your family." in english
    # 旧数据只有 genre 没有 subject_code 时也识别为英语写作
    legacy = pdf_text(render_writing_pdf({"title_or_prompt": "My family", "genre": "句子仿写"}, "三年级"))
    assert "英语 · 写作练习" in legacy


def _horizontal_line_ys(data: bytes, page_index: int = 0) -> list[float]:
    reader = PdfReader(BytesIO(data))
    content = reader.pages[page_index].get_contents().get_data().decode("latin-1")
    ys: list[float] = []
    for line in content.splitlines():
        parts = line.split()
        if len(parts) >= 8 and parts[-1] == "S" and parts[-2] == "l" and parts[3] == "m":
            try:
                x1, y1, x2, y2 = (float(parts[1]), float(parts[2]), float(parts[4]), float(parts[5]))
            except ValueError:
                continue
            if abs(y1 - y2) < 0.01 and abs(x2 - x1) > 20:
                ys.append(y1)
    return ys


def test_chinese_composition_grid_fills_each_page():
    for lines in (12, 20):
        data = render_writing_pdf(
            {"title_or_prompt": "写一次难忘的经历", "genre": "记叙文", "writing_lines": lines},
            "三年级",
        )
        ys = _horizontal_line_ys(data)
        assert ys, "composition PDF should draw tianzige grid lines"
        # Grid reaches close to the bottom printable margin instead of stopping mid-page.
        assert min(ys) < 95
        assert max(ys) - min(ys) > 500


class FakeQuery:
    def __init__(self, rows):
        self.rows = list(rows)

    def filter_by(self, **criteria):
        self.rows = [
            row for row in self.rows
            if all(getattr(row, key, None) == value for key, value in criteria.items())
        ]
        return self

    def order_by(self, *_args, **_kwargs):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, items):
        self.grades = [Grade(id=3, grade_number=3, display_name="三年级")]
        self.items = items

    def query(self, model):
        return FakeQuery(self.grades if model is Grade else self.items)

    def add(self, _row):
        pass

    def commit(self):
        pass

    def close(self):
        pass


def test_chinese_and_english_print_endpoints_forward_template_mode(tmp_path, monkeypatch):
    from app.core.config import settings

    captured = {}

    def render_chinese(items, grade, include_answer_sheet=True, **kwargs):
        captured["chinese"] = {"items": items, "grade": grade, "include": include_answer_sheet, "kwargs": kwargs}
        return b"%PDF-chinese"

    def render_english(items, grade, include_answer_sheet=True, **kwargs):
        captured["english"] = {"items": items, "grade": grade, "include": include_answer_sheet, "kwargs": kwargs}
        return b"%PDF-english"

    monkeypatch.setattr("app.api.chinese.render_chinese_pdf", render_chinese)
    monkeypatch.setattr("app.api.english.render_english_pdf", render_english)
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path))

    chinese_db = FakeSession([
        ChineseItem(
            id=1,
            item_type="character",
            grade_id=3,
            title="两",
            content="两",
            pinyin="liǎng",
            character_category="category_1",
            radical="一",
            stroke_count=7,
            structure="独体字",
            words_json=["两个"],
            rights_basis="用户提供",
            status="published",
        )
    ])
    english_db = FakeSession([
        EnglishItem(
            id=1,
            item_type="word",
            grade_id=3,
            english_text="apple",
            chinese_meaning="苹果",
            plural_form="apples",
            example_sentence="I like apples.",
            rights_basis="用户提供",
            status="published",
        )
    ])

    app.dependency_overrides[get_db] = lambda: chinese_db
    client = TestClient(app)
    try:
        response = client.post(
            "/api/v1/chinese/prints",
            json={"grade": 3, "item_ids": [1], "template_mode": "tianzige", "include_answer_sheet": True},
        )
        assert response.status_code == 200
        assert captured["chinese"]["kwargs"] == {"template_mode": "tianzige"}
        assert captured["chinese"]["items"][0]["character_category"] == "category_1"
        assert captured["chinese"]["items"][0]["words_json"] == ["两个"]
        assert captured["chinese"]["items"][0]["radical"] == "一"
    finally:
        app.dependency_overrides.clear()

    app.dependency_overrides[get_db] = lambda: english_db
    client = TestClient(app)
    try:
        response = client.post(
            "/api/v1/english/prints",
            json={"grade": 3, "item_ids": [1], "template_mode": "four_line", "include_answer_sheet": False},
        )
        assert response.status_code == 200
        assert captured["english"]["kwargs"] == {"template_mode": "four_line"}
        assert captured["english"]["include"] is False
        assert captured["english"]["items"][0]["plural_form"] == "apples"
        assert captured["english"]["items"][0]["example_sentence"] == "I like apples."
    finally:
        app.dependency_overrides.clear()


def test_english_reading_wraps_by_word_and_prints_questions():
    passage = {
        "title": "Our Playground",
        "genre": "说明文",
        "body": "Our school has a big playground. In the morning, we do morning exercises there. At break time, some students run and jump. Some play football. We all like our playground.",
    }
    questions = [
        {
            "question_no": 1,
            "question_type": "简答题",
            "question_text": "Where do the students do morning exercises?",
            "answer": "On the playground.",
            "points": 3,
        },
        {
            "question_no": 2,
            "question_type": "选择题",
            "question_text": "What do some students do at break time?",
            "options_json": ["A. Read books.", "B. Run, jump and play football.", "C. Go to the library."],
            "answer": "B",
            "points": 3,
        },
    ]
    text = pdf_text(render_reading_pdf(passage, questions, "三年级", True, subject_code="english"))
    normalized = " ".join(text.split())
    assert "some students run and jump" in normalized
    assert "阅读理解练习" in text
    assert "Our Playground" in text
    assert "Choose or write the best answer." in text
    assert "参考答案" in text
    assert "B. Run, jump and play football." in normalized
