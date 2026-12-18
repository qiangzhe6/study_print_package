from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.core.password import hash_password
from app.db import get_db
from app.main import app
from app.models.models import (
    Admin, EnglishExercise, Grade, ImportJob, Permission, ReadingPassage, ReadingQuestion,
    Role, RolePermission, SourceFile, StagingRecord, Subject, WritingTask,
)


class FakeQuery:
    def __init__(self, db, model):
        self.db = db
        self.model = model
        self.rows = list(db.rows.get(model, []))

    def filter_by(self, **criteria):
        self.rows = [row for row in self.rows if all(getattr(row, key, None) == value for key, value in criteria.items())]
        return self

    def filter(self, *criteria, **_kwargs):
        if self.model is RolePermission:
            allowed_role_ids = set()
            for row in self.rows:
                if getattr(row, "role_id", None) in {1}:
                    allowed_role_ids.add(row.role_id)
            if allowed_role_ids:
                self.rows = [row for row in self.rows if row.role_id in allowed_role_ids]
        return self

    def join(self, *_args, **_kwargs):
        return self

    def order_by(self, *_args, **_kwargs):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, template_code, payload):
        role = Role(id=1, role_code="super_admin")
        admin = Admin(id=1, username="editor", password_hash=hash_password("correct-horse-battery-2026"), display_name="内容编辑", role_id=1, status="active")
        subject_code = "chinese" if template_code in {"reading_passage_v11", "reading_question_v11", "writing_task_v11", "chinese_vocab_v11", "chinese_text_v11"} else "english"
        subject = Subject(id=2 if subject_code == "chinese" else 3, code=subject_code, name="语文" if subject_code == "chinese" else "英语", enabled=True)
        source = SourceFile(id=1, original_filename="template.xlsx", storage_key="storage/template.xlsx", file_hash="hash", source_description="授权测试资料", rights_basis="已审核授权")
        grade = Grade(id=3, grade_number=3, display_name="三年级")
        job = ImportJob(id=1, source_file_id=1, subject_id=subject.id, content_type=template_code, template_code=template_code, replace_existing=False, grade_id=3, status="approved", total_rows=1, valid_rows=1, error_rows=0, created_at=datetime.now(timezone.utc))
        record = StagingRecord(id=1, import_job_id=1, row_no=2, raw_payload=payload, normalized_payload={**payload, "source_note": "授权测试资料", "rights_basis": "已审核授权", "grade": 3}, validation_errors=[], review_status="approved")
        permission_publish = Permission(id=1, permission_code="content.publish")
        permission_login = Permission(id=2, permission_code="imports.manage")
        role_permissions = [RolePermission(role_id=1, permission_id=1), RolePermission(role_id=1, permission_id=2)]
        self.rows = {
            Admin: [admin], Role: [role], Permission: [permission_publish, permission_login], RolePermission: role_permissions,
            Subject: [subject], SourceFile: [source], Grade: [grade],
            ImportJob: [job], StagingRecord: [record], ReadingPassage: [], ReadingQuestion: [],
            WritingTask: [], EnglishExercise: [],
        }
        self.allowed_permissions = {(1, "content.publish"), (1, "content.review"), (1, "imports.manage")}
        self.next_id = 10

    def query(self, model):
        return FakeQuery(self, model)

    def add(self, row):
        self.rows.setdefault(type(row), []).append(row)

    def flush(self):
        for rows in self.rows.values():
            for row in rows:
                if getattr(row, "id", None) is None:
                    row.id = self.next_id
                    self.next_id += 1

    def commit(self):
        self.flush()

    def rollback(self):
        pass


def login(client):
    response = client.post("/api/v1/admin/login", json={"username": "editor", "password": "correct-horse-battery-2026"})
    assert response.status_code == 200
    return response.json()["access_token"]


def test_reading_passage_publish():
    db = FakeSession("reading_passage_v11", {"passage_code": "P001", "title": "阅读文章", "body": "已发布文章正文", "genre": "记叙文", "difficulty": "基础"})
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        token = login(client)
        response = client.post("/api/v1/admin/imports/1/publish", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert response.json()["published_count"] == 1
        assert len(db.rows[ReadingPassage]) == 1
    finally:
        app.dependency_overrides.clear()


def test_reading_question_publish_requires_published_passage():
    db = FakeSession("reading_question_v11", {"passage_code": "P999", "question_no": 1, "question_type": "选择题", "question_text": "文章主要写了什么？", "options_json": '["A. A","B. B"]', "answer": "A", "points": 2})
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        token = login(client)
        response = client.post("/api/v1/admin/imports/1/publish", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 422
        assert "未发布" in response.json()["detail"]
    finally:
        app.dependency_overrides.clear()


def test_writing_task_publish():
    db = FakeSession("writing_task_v11", {"genre": "记叙文", "title_or_prompt": "难忘的一天", "requirements": "不少于300字", "writing_lines": 20})
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        token = login(client)
        response = client.post("/api/v1/admin/imports/1/publish", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert len(db.rows[WritingTask]) == 1
    finally:
        app.dependency_overrides.clear()


def test_english_exercise_publish():
    db = FakeSession("english_exercise_v11", {"unit": "Unit 1", "exercise_type": "翻译", "prompt": "Translate this.", "answer": "翻译这句话。", "difficulty": "基础"})
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        token = login(client)
        response = client.post("/api/v1/admin/imports/1/publish", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 200
        assert len(db.rows[EnglishExercise]) == 1
    finally:
        app.dependency_overrides.clear()
