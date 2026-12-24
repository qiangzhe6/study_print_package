from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models.models import EnglishItem, Grade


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


def make_item(item_id, status="published", item_type="word", text="book"):
    return EnglishItem(
        id=item_id,
        item_type=item_type,
        grade_id=3,
        english_text=text,
        chinese_meaning="书",
        phonetic="bʊk",
        part_of_speech="n.",
        rights_basis="已审核授权",
        status=status,
    )


def with_database(db):
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def test_english_generate_only_returns_published_content():
    db = FakeSession([
        make_item(1, text="book"),
        make_item(2, status="draft", text="draft_word"),
        make_item(3, item_type="sentence", text="I like reading."),
    ])
    client = with_database(db)
    try:
        response = client.post("/api/v1/english/generate", json={
            "grade": 3,
            "item_type": "word",
            "count": 10,
        })
        assert response.status_code == 200
        body = response.json()
        assert body["total_available"] == 1
        assert [item["english_text"] for item in body["items"]] == ["book"]
        assert body["items"][0]["id"] == 1
    finally:
        app.dependency_overrides.clear()


def test_english_generate_returns_empty_when_no_published_material():
    client = with_database(FakeSession([make_item(1, status="review")]))
    try:
        response = client.post("/api/v1/english/generate", json={
            "grade": 3,
            "item_type": "phrase",
            "count": 10,
        })
        assert response.status_code == 200
        assert response.json()["items"] == []
        assert response.json()["total_available"] == 0
    finally:
        app.dependency_overrides.clear()


def test_english_print_rejects_unpublished_ids_and_downloads_pdf(tmp_path, monkeypatch):
    from app.core.config import settings

    db = FakeSession([
        make_item(1, text="book"),
        make_item(2, status="disabled", text="removed_word"),
    ])
    captured = {}

    def render(items, grade, include_answer_sheet=True):
        captured["items"] = items
        captured["grade"] = grade
        captured["include_answer_sheet"] = include_answer_sheet
        return b"%PDF-test"

    monkeypatch.setattr("app.api.english.render_english_pdf", render)
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path))
    client = with_database(db)
    try:
        rejected = client.post("/api/v1/english/prints", json={"grade": 3, "item_ids": [2]})
        assert rejected.status_code == 404

        created = client.post("/api/v1/english/prints", json={
            "grade": 3,
            "item_ids": [1],
            "include_answer_sheet": False,
        })
        assert created.status_code == 200
        assert captured["items"][0]["english_text"] == "book"
        assert captured["grade"] == "三年级"
        assert captured["include_answer_sheet"] is False

        downloaded = client.get(created.json()["download_url"])
        assert downloaded.status_code == 200
        assert downloaded.content == b"%PDF-test"
    finally:
        app.dependency_overrides.clear()
