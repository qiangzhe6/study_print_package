from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.core.password import hash_password
from app.db import get_db
from app.main import app
from app.models.models import (
    Admin,
    ChineseItem,
    EnglishItem,
    Grade,
    ImportJob,
    MathWordProblem,
    Role,
    RolePermission,
    SourceFile,
    StagingRecord,
    Subject,
)


class FakeQuery:
    def __init__(self, db, model):
        self.db = db
        self.model = model
        self.rows = list(db.rows.get(model, []))

    def filter_by(self, **criteria):
        self.rows = [
            row for row in self.rows
            if all(getattr(row, key, None) == value for key, value in criteria.items())
        ]
        return self

    def join(self, *_args, **_kwargs):
        return self

    def filter(self, *criteria):
        if self.model is RolePermission:
            requested = {}
            for criterion in criteria:
                left = getattr(criterion, "left", None)
                right = getattr(criterion, "right", None)
                if left is not None and hasattr(right, "value"):
                    requested[left.name] = right.value
            allowed = (requested.get("role_id"), requested.get("permission_code"))
            self.rows = [object()] if allowed in self.db.allowed_permissions else []
        return self

    def order_by(self, *_args, **_kwargs):
        return self

    def limit(self, count):
        self.rows = self.rows[:count]
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, permissions=None):
        role = Role(id=1, role_code="content_admin", role_name="内容管理员")
        admin = Admin(
            id=1,
            username="editor",
            password_hash=hash_password("correct-horse-battery-2026"),
            display_name="内容编辑",
            role_id=1,
            status="active",
        )
        self.rows = {
            Admin: [admin],
            Role: [role],
            Subject: [
                Subject(id=1, code="math", name="数学", enabled=True),
                Subject(id=2, code="chinese", name="语文", enabled=True),
                Subject(id=3, code="english", name="英语", enabled=True),
            ],
            Grade: [Grade(id=n, grade_number=n, display_name=f"{n}年级") for n in range(1, 7)],
        }
        self.allowed_permissions = {(1, code) for code in (permissions or set())}
        self.next_id = 1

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

    def close(self):
        pass


def authorized_session():
    return FakeSession({"imports.manage", "content.review", "content.publish"})


def login(client):
    response = client.post(
        "/api/v1/admin/login",
        json={"username": "editor", "password": "correct-horse-battery-2026"},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_admin_login_rejects_bad_password_and_issues_token_for_valid_admin():
    db = authorized_session()
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        failed = client.post(
            "/api/v1/admin/login",
            json={"username": "editor", "password": "wrong-password-2026"},
        )
        assert failed.status_code == 401
        token = login(client)
        assert token
        assert db.rows[Admin][0].last_login_at is not None
    finally:
        app.dependency_overrides.clear()


def test_import_review_and_publish_flow(tmp_path, monkeypatch):
    from app.core.config import settings

    db = authorized_session()
    app.dependency_overrides[get_db] = lambda: db
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path))
    try:
        client = TestClient(app)
        token = login(client)
        headers = {"Authorization": f"Bearer {token}"}
        uploaded = client.post(
            "/api/v1/admin/imports",
            headers=headers,
            data={
                "subject": "math",
                "content_type": "word_problem",
                "source_description": "教师原创练习",
                "rights_basis": "原创自编",
                "grade": "3",
            },
            files={"file": ("problems.csv", "question_type,stem,answer\n应用题,小明有3个苹果又买2个共几个？,5个\n", "text/csv")},
        )
        assert uploaded.status_code == 201, uploaded.text
        job = uploaded.json()
        assert job["status"] == "review_required"
        assert job["total_rows"] == job["valid_rows"] == 1
        staging = job["records"][0]
        assert staging["review_status"] == "pending"
        assert staging["raw_payload"]["stem"] == "小明有3个苹果又买2个共几个？"
        assert staging["normalized_payload"]["rights_basis"] == "原创自编"
        assert db.rows[SourceFile][0].storage_key.startswith(str(tmp_path))

        reviewed = client.patch(
            f"/api/v1/admin/imports/{job['id']}/records/{staging['id']}/review",
            headers=headers,
            data={"decision": "approved"},
        )
        assert reviewed.status_code == 200, reviewed.text
        assert reviewed.json()["job_status"] == "approved"

        published = client.post(f"/api/v1/admin/imports/{job['id']}/publish", headers=headers)
        assert published.status_code == 200, published.text
        assert published.json() == {"id": job["id"], "status": "published", "published_count": 1}
        item = db.rows[MathWordProblem][0]
        assert item.status == "published"
        assert item.rights_basis == "原创自编"
        assert db.rows[StagingRecord][0].review_status == "published"
        assert db.rows[ImportJob][0].status == "published"
    finally:
        app.dependency_overrides.clear()


def test_invalid_record_can_be_corrected_then_approved_and_published(tmp_path, monkeypatch):
    from app.core.config import settings

    db = authorized_session()
    app.dependency_overrides[get_db] = lambda: db
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path))
    try:
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {login(client)}"}
        uploaded = client.post(
            "/api/v1/admin/imports",
            headers=headers,
            data={
                "subject": "chinese",
                "content_type": "vocabulary",
                "source_description": "教师自编词语",
                "rights_basis": "原创自编",
                "grade": "3",
            },
            files={"file": ("items.csv", "item_type,content\ninvalid,春天\n", "text/csv")},
        )
        assert uploaded.status_code == 201, uploaded.text
        job = uploaded.json()
        record = job["records"][0]
        assert record["validation_errors"]

        rejected = client.patch(
            f"/api/v1/admin/imports/{job['id']}/records/{record['id']}/review",
            headers=headers,
            data={"decision": "approved"},
        )
        assert rejected.status_code == 422

        corrected = client.patch(
            f"/api/v1/admin/imports/{job['id']}/records/{record['id']}",
            headers=headers,
            json={"normalized_payload": {"item_type": "word", "content": "春天", "grade": 3}},
        )
        assert corrected.status_code == 200, corrected.text
        assert corrected.json()["review_status"] == "pending"
        assert corrected.json()["validation_errors"] == []

        approved = client.patch(
            f"/api/v1/admin/imports/{job['id']}/records/{record['id']}/review",
            headers=headers,
            data={"decision": "approved"},
        )
        assert approved.status_code == 200, approved.text
        published = client.post(f"/api/v1/admin/imports/{job['id']}/publish", headers=headers)
        assert published.status_code == 200, published.text
        assert db.rows[ChineseItem][0].status == "published"
        assert db.rows[ChineseItem][0].content == "春天"
    finally:
        app.dependency_overrides.clear()


def test_import_api_requires_login_and_permission():
    db = FakeSession(set())
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        unauthenticated = client.get("/api/v1/admin/imports/1")
        assert unauthenticated.status_code == 401
        unauthenticated_list = client.get("/api/v1/admin/imports")
        assert unauthenticated_list.status_code == 401
        token = login(client)
        forbidden = client.get(
            "/api/v1/admin/imports/1",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert forbidden.status_code == 403
        forbidden_list = client.get(
            "/api/v1/admin/imports",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert forbidden_list.status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_import_job_list_returns_database_task_summary():
    db = authorized_session()
    db.rows[SourceFile] = [SourceFile(
        id=1,
        original_filename="sample.csv",
        storage_key="private/sample.csv",
        file_hash="a" * 64,
        source_description="原创资料",
        rights_basis="原创自编",
        uploader_admin_id=1,
    )]
    db.rows[ImportJob] = [ImportJob(
        id=1,
        source_file_id=1,
        subject_id=1,
        content_type="word_problem",
        grade_id=1,
        status="review_required",
        total_rows=2,
        valid_rows=1,
        error_rows=1,
        created_by=1,
        created_at=datetime.now(timezone.utc),
    )]
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {login(client)}"}
        response = client.get("/api/v1/admin/imports", headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()[0]["filename"] == "sample.csv"
        assert response.json()[0]["subject"] == "math"
        assert response.json()[0]["total_rows"] == 2
    finally:
        app.dependency_overrides.clear()
