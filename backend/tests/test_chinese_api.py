from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models.models import ChineseItem, Grade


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
        self.added = []

    def query(self, model):
        return FakeQuery(self.grades if model is Grade else self.items)

    def add(self, row):
        self.added.append(row)

    def commit(self):
        pass

    def close(self):
        pass


def make_item(item_id, status="published", item_type="character", content="山"):
    return ChineseItem(
        id=item_id,
        item_type=item_type,
        grade_id=3,
        title=f"资料{item_id}",
        lesson_name="第一课",
        content=content,
        pinyin="shān",
        annotation=None,
        rights_basis="已审核授权",
        status=status,
    )


def with_database(db):
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def test_chinese_generate_only_returns_published_content():
    db = FakeSession([
        make_item(1, content="山"),
        make_item(2, status="draft", content="未审核内容"),
        make_item(3, item_type="word", content="高山"),
    ])
    client = with_database(db)
    try:
        response = client.post("/api/v1/chinese/generate", json={
            "grade": 3,
            "item_type": "character",
            "count": 10,
        })
        assert response.status_code == 200
        body = response.json()
        assert body["total_available"] == 1
        assert [item["content"] for item in body["items"]] == ["山"]
        assert body["items"][0]["id"] == 1
    finally:
        app.dependency_overrides.clear()


def test_chinese_generate_returns_empty_when_no_published_material():
    client = with_database(FakeSession([make_item(1, status="review")]))
    try:
        response = client.post("/api/v1/chinese/generate", json={
            "grade": 3,
            "item_type": "poem",
            "count": 10,
        })
        assert response.status_code == 200
        assert response.json()["items"] == []
        assert response.json()["total_available"] == 0
    finally:
        app.dependency_overrides.clear()


def test_chinese_print_only_uses_published_ids_and_downloads_pdf(tmp_path, monkeypatch):
    from app.core.config import settings

    db = FakeSession([
        make_item(1, content="已发布内容"),
        make_item(2, status="draft", content="草稿内容"),
    ])
    captured = {}

    def render(items, grade, include_answer_sheet=True):
        captured["items"] = items
        captured["grade"] = grade
        captured["include_answer_sheet"] = include_answer_sheet
        return b"%PDF-test"

    monkeypatch.setattr("app.api.chinese.render_chinese_pdf", render)
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path))
    client = with_database(db)
    try:
        rejected = client.post("/api/v1/chinese/prints", json={"grade": 3, "item_ids": [2]})
        assert rejected.status_code == 404

        created = client.post("/api/v1/chinese/prints", json={
            "grade": 3,
            "item_ids": [1],
            "include_answer_sheet": False,
        })
        assert created.status_code == 200
        assert captured["items"][0]["content"] == "已发布内容"
        assert captured["grade"] == "三年级"
        assert captured["include_answer_sheet"] is False

        downloaded = client.get(created.json()["download_url"])
        assert downloaded.status_code == 200
        assert downloaded.content == b"%PDF-test"
    finally:
        app.dependency_overrides.clear()
