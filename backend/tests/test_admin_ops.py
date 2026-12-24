from sqlalchemy.sql import operators as sql_ops
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.api.admin_ops import (
    _build_trend_points,
    _job_subject,
    _subject_usage,
)
from app.core.security import create_admin_token
from app.db import get_db
from app.main import app
from app.models.models import (
    Admin,
    AdminAuditLog,
    ChineseItem,
    ContentAuditLog,
    EnglishExercise,
    EnglishItem,
    Grade,
    MathWordProblem,
    MiniUserVisit,
    Permission,
    PrintJob,
    ReadingPassage,
    Role,
    RolePermission,
    User,
    V12Content,
    WritingTask,
)


class FakeQuery:
    def __init__(self, db, key, rows):
        self.db = db
        self.key = key
        self.rows = list(rows)

    def filter_by(self, **criteria):
        self.rows = [
            row
            for row in self.rows
            if all(getattr(row, key, None) == value for key, value in criteria.items())
        ]
        return self

    def join(self, *_args, **_kwargs):
        return self

    def outerjoin(self, *_args, **_kwargs):
        return self

    def group_by(self, *_args, **_kwargs):
        return self

    def subquery(self):
        return DummySubquery()

    def filter(self, *criteria):
        if self.key is RolePermission:
            requested = {}
            for criterion in criteria:
                left = getattr(criterion, "left", None)
                right = getattr(criterion, "right", None)
                if left is not None and hasattr(right, "value"):
                    requested[getattr(left, "name", None)] = right.value
            allowed = (requested.get("role_id"), requested.get("permission_code"))
            self.rows = [object()] if allowed in self.db.allowed_permissions else []
            return self
        if self.key == "user_rows":
            for criterion in criteria:
                self.rows = [
                    row for row in self.rows if self._matches(row[0], criterion)
                ]
            return self
        for criterion in criteria:
            self.rows = [row for row in self.rows if self._matches(row, criterion)]
        return self

    def _matches(self, row, criterion):
        left = getattr(criterion, "left", None)
        right = getattr(criterion, "right", None)
        if left is None or not hasattr(right, "value"):
            return True
        name = getattr(left, "name", None)
        if name is None:
            return True
        if isinstance(row, tuple) and len(row) == 1:
            row = row[0]
        if not hasattr(row, name):
            return True
        value = right.value
        operation = getattr(criterion, "operator", None)
        actual = getattr(row, name, None)
        if operation is sql_ops.in_op or (
            isinstance(value, (list, tuple, set)) and operation is sql_ops.eq
        ):
            return actual in set(value)
        if operation is sql_ops.ne:
            return actual != value
        if operation is sql_ops.ge:
            return actual is not None and actual >= value
        if operation is sql_ops.gt:
            return actual is not None and actual > value
        if operation is sql_ops.le:
            return actual is not None and actual <= value
        if operation is sql_ops.lt:
            return actual is not None and actual < value
        if operation is sql_ops.eq:
            return actual == value
        return True

    def order_by(self, *_args, **_kwargs):
        return self

    def offset(self, count):
        self.rows = self.rows[count:]
        return self

    def limit(self, count):
        self.rows = self.rows[:count]
        return self

    def count(self):
        return len(self.rows)

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows


class DummyColumn:
    def __init__(self, name):
        self.name = name


class DummyColumns:
    def __init__(self):
        self.user_id = DummyColumn("user_id")
        self.visit_count = DummyColumn("visit_count")
        self.print_count = DummyColumn("print_count")


class DummySubquery:
    def __init__(self):
        self.c = DummyColumns()


class FakeSession:
    def __init__(self, permissions=None):
        self.rows = {
            Admin: [
                Admin(
                    id=1,
                    username="admin",
                    password_hash="x",
                    display_name="管理员",
                    role_id=1,
                    status="active",
                )
            ],
            Role: [Role(id=1, role_code="super_admin", role_name="超级管理员")],
            Grade: [
                Grade(id=n, grade_number=n, display_name=f"{n}年级")
                for n in range(1, 7)
            ],
            MathWordProblem: [],
            ChineseItem: [],
            EnglishItem: [],
            EnglishExercise: [],
            ReadingPassage: [],
            WritingTask: [],
            MiniUserVisit: [],
            PrintJob: [],
            User: [],
            V12Content: [],
            ContentAuditLog: [],
            AdminAuditLog: [],
        }
        self.column_rows = {}
        self.user_rows = []
        self.allowed_permissions = {
            (1, code)
            for code in (
                permissions
                if permissions is not None
                else {
                    "dashboard.read",
                    "content.read",
                    "content.write",
                    "users.read",
                }
            )
        }
        self.next_id = 100

    def query(self, *models):
        if len(models) == 1:
            model = models[0]
            if isinstance(model, type):
                return FakeQuery(self, model, self.rows.get(model, []))
            key = (model.class_.__name__, model.key)
            return FakeQuery(self, key, self.column_rows.get(key, []))
        if models[0] is User and len(models) == 3:
            return FakeQuery(self, "user_rows", self.user_rows)
        key = tuple(
            f"{model.class_.__name__}.{model.key}"
            if hasattr(model, "class_") and hasattr(model, "key")
            else getattr(model, "name", str(model))
            for model in models
        )
        return FakeQuery(self, key, self.column_rows.get(key, []))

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

    def refresh(self, _row):
        pass

    def delete(self, row):
        rows = self.rows.get(type(row), [])
        if row in rows:
            rows.remove(row)

    def rollback(self):
        pass

    def close(self):
        pass


def auth_headers():
    token = create_admin_token(admin_id=1, role_code="super_admin")
    return {"Authorization": f"Bearer {token}"}


def with_database(db):
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def make_math_problem(problem_id, *, grade_id=1, semester="上册", question_type="应用题", status="published"):
    return MathWordProblem(
        id=problem_id,
        grade_id=grade_id,
        semester=semester,
        question_type=question_type,
        stem=f"小明有 {problem_id} 个苹果，又买了 2 个，一共有多少个？",
        answer=str(problem_id + 2),
        explanation="加法",
        difficulty="basic",
        knowledge_point="加法",
        knowledge_tags=["加法"],
        options_json=None,
        sort_order=problem_id,
        unit_name="第一单元",
        source_note="原创生成",
        rights_basis="原创生成",
        status=status,
        created_at=datetime(2026, 12, 20, tzinfo=timezone.utc),
        updated_at=datetime(2026, 12, 20, tzinfo=timezone.utc),
    )


def test_overview_helper_functions():
    assert _job_subject("math_oral", {"subject": "math"}) == "math"
    assert _job_subject("reading", {"subject": "chinese"}) == "chinese"
    assert _job_subject("english_exercise", {"subject": "english"}) == "english"
    assert _job_subject("math_word_problem", {}) == "math"
    assert _job_subject("unknown", {}) is None

    usage = _subject_usage(
        [
            ("math_oral", {"subject": "math"}, "completed"),
            ("reading", {"subject": "chinese"}, "completed"),
            ("reading", {"subject": "chinese"}, "completed"),
            ("english_exercise", {"subject": "english"}, "failed"),
        ]
    )
    assert [(row["subject"], row["count"]) for row in usage] == [
        ("math", 1),
        ("chinese", 2),
        ("english", 0),
    ]
    assert usage[0]["percent"] == 33.3

    today = datetime(2026, 12, 23).date()
    points = _build_trend_points(
        7,
        today,
        [datetime(2026, 12, 23, 1, tzinfo=timezone.utc)],
        [datetime(2026, 12, 22, 1, tzinfo=timezone.utc)],
        [datetime(2026, 12, 23, 2, tzinfo=timezone.utc)],
    )
    assert len(points) == 7
    assert points[-1]["date"] == "2026-12-23"
    assert points[-1]["visits"] == 1
    assert points[-1]["registrations"] == 1
    assert points[-2]["prints"] == 1


def test_overview_endpoint_returns_totals_trends_and_subject_usage():
    db = FakeSession()
    now = datetime.now(timezone.utc)
    db.rows[MathWordProblem] = [
        make_math_problem(1, status="published"),
        make_math_problem(2, status="draft"),
    ]
    db.rows[User] = [
        User(id=1, client_id_hash="a", status="active", created_at=now, last_active_at=now),
        User(id=2, client_id_hash="b", status="active", created_at=now, last_active_at=now),
    ]
    db.rows[MiniUserVisit] = [
        MiniUserVisit(id=1, user_id=1, visited_at=now),
        MiniUserVisit(id=2, user_id=2, visited_at=now),
    ]
    db.rows[PrintJob] = [
        PrintJob(
            id=1,
            user_id=1,
            content_type="math_oral",
            settings_json={"subject": "math"},
            record_snapshot={},
            status="completed",
            created_at=now,
        ),
        PrintJob(
            id=2,
            user_id=1,
            content_type="reading",
            settings_json={"subject": "chinese"},
            record_snapshot={},
            status="completed",
            created_at=now,
        ),
        PrintJob(
            id=3,
            user_id=2,
            content_type="english_exercise",
            settings_json={"subject": "english"},
            record_snapshot={},
            status="failed",
            created_at=now,
        ),
    ]
    db.column_rows[("MiniUserVisit", "visited_at")] = [(now,), (now,)]
    db.column_rows[("PrintJob", "created_at")] = [(now,), (now,)]
    db.column_rows[("User", "created_at")] = [(now,), (now,)]
    db.column_rows[("PrintJob.content_type", "PrintJob.settings_json", "PrintJob.status")] = [
        ("math_oral", {"subject": "math"}, "completed"),
        ("reading", {"subject": "chinese"}, "completed"),
        ("english_exercise", {"subject": "english"}, "failed"),
    ]

    client = with_database(db)
    try:
        response = client.get("/api/v1/admin/overview?days=7", headers=auth_headers())
        assert response.status_code == 200
        body = response.json()
        assert body["totals"]["content_count"] == 2
        assert body["totals"]["published_content_count"] == 1
        assert body["totals"]["user_count"] == 2
        assert body["totals"]["print_count"] == 2
        assert body["totals"]["today_visits"] == 2
        assert body["totals"]["today_prints"] == 2
        assert body["trends"]["days"] == 7
        assert len(body["trends"]["points"]) == 7
        assert body["trends"]["points"][-1]["visits"] == 2
        assert body["trends"]["points"][-1]["prints"] == 2
        assert body["trends"]["points"][-1]["registrations"] == 2
        usage = {row["subject"]: row["count"] for row in body["subject_usage"]}
        assert usage == {"math": 1, "chinese": 1, "english": 0}

        invalid = client.get("/api/v1/admin/overview?days=14", headers=auth_headers())
        assert invalid.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_content_stats_matrix_counts_by_subject_grade_and_type():
    db = FakeSession()
    db.rows[MathWordProblem] = [
        make_math_problem(1, grade_id=1, question_type="应用题"),
        make_math_problem(2, grade_id=1, question_type="计算练习"),
        make_math_problem(3, grade_id=2, question_type="思维综合题"),
    ]
    db.rows[ChineseItem] = [
        ChineseItem(id=1, item_type="character", grade_id=1, content="山", title="山", status="published"),
        ChineseItem(id=2, item_type="word", grade_id=1, content="山水", title="山水", status="published"),
    ]
    db.rows[EnglishItem] = [
        EnglishItem(id=1, item_type="word", grade_id=1, english_text="book", status="published"),
    ]
    db.rows[EnglishExercise] = [
        EnglishExercise(id=1, grade_id=1, exercise_type="grammar", prompt="I ___ a student.", status="published"),
    ]
    db.rows[ReadingPassage] = [
        ReadingPassage(id=1, passage_code="p1", grade_id=1, subject_code="chinese", title="阅读", body="正文", rights_basis="原创生成", status="published"),
        ReadingPassage(id=2, passage_code="p2", grade_id=1, subject_code="english", title="Reading", body="Body", rights_basis="原创生成", status="published"),
    ]
    db.rows[WritingTask] = [
        WritingTask(id=1, grade_id=1, subject_code="chinese", genre="记叙文", title_or_prompt="我的家", rights_basis="原创生成", status="published"),
        WritingTask(id=2, grade_id=1, subject_code="english", genre="essay", title_or_prompt="My family", rights_basis="原创生成", status="published"),
    ]
    db.column_rows[("Grade.id", "Grade.grade_number", "Grade.display_name")] = [
        (1, 1, "一年级"),
        (2, 2, "二年级"),
    ]
    db.column_rows[("MathWordProblem.grade_id", "MathWordProblem.question_type")] = [
        (1, "应用题"),
        (1, "计算练习"),
        (2, "思维综合题"),
    ]
    db.column_rows[("ChineseItem.grade_id", "ChineseItem.item_type")] = [
        (1, "character"),
        (1, "word"),
    ]
    db.column_rows[("EnglishItem.grade_id", "EnglishItem.item_type")] = [(1, "word")]
    db.column_rows[("EnglishExercise", "grade_id")] = [(1,)]
    db.column_rows[("ReadingPassage.grade_id", "ReadingPassage.subject_code")] = [
        (1, "chinese"),
        (1, "english"),
    ]
    db.column_rows[("WritingTask.grade_id", "WritingTask.subject_code", "WritingTask.genre")] = [
        (1, "chinese", "记叙文"),
        (1, "english", "essay"),
    ]

    client = with_database(db)
    try:
        response = client.get("/api/v1/admin/content/stats", headers=auth_headers())
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 11
        math = body["subjects"]["math"]
        assert math["total"] == 3
        grade1 = next(row for row in math["rows"] if row["grade"] == 1)
        assert grade1["counts"]["word_problem"] == 1
        assert grade1["counts"]["calculation"] == 1
        assert grade1["counts"]["thinking"] == 0
        chinese = body["subjects"]["chinese"]
        assert chinese["totals"]["counts"]["character"] == 1
        assert chinese["totals"]["counts"]["word"] == 1
        assert chinese["totals"]["counts"]["reading"] == 1
        assert chinese["totals"]["counts"]["writing"] == 1
        english = body["subjects"]["english"]
        assert english["totals"]["counts"]["word"] == 1
        assert english["totals"]["counts"]["exercise"] == 1
        assert english["totals"]["counts"]["reading"] == 1
        assert english["totals"]["counts"]["writing"] == 1
    finally:
        app.dependency_overrides.clear()


def test_content_list_defaults_and_pagination():
    db = FakeSession()
    db.rows[MathWordProblem] = [
        make_math_problem(i, grade_id=1, semester="上册", question_type="应用题")
        for i in range(1, 13)
    ] + [
        make_math_problem(20, grade_id=1, semester="下册", question_type="应用题"),
        make_math_problem(21, grade_id=1, semester="上册", question_type="计算练习"),
        make_math_problem(22, grade_id=2, semester="上册", question_type="应用题"),
    ]
    db.column_rows[("Grade.id", "Grade.grade_number", "Grade.display_name")] = [
        (1, 1, "一年级"),
        (2, 2, "二年级"),
    ]
    client = with_database(db)
    try:
        first = client.get("/api/v1/admin/content", headers=auth_headers())
        assert first.status_code == 200
        body = first.json()
        assert body["filters"] == {
            "subject": "math",
            "content_type": "word_problem",
            "grade": 1,
            "semester": "上册",
        }
        assert body["total"] == 12
        assert body["page"] == 1
        assert body["page_size"] == 10
        assert body["pages"] == 2
        assert len(body["items"]) == 10
        assert body["items"][0]["content_type"] == "word_problem"
        assert body["items"][0]["type_label"] == "应用题"

        second = client.get("/api/v1/admin/content?page=2", headers=auth_headers())
        assert second.status_code == 200
        assert len(second.json()["items"]) == 2

        all_semesters = client.get(
            "/api/v1/admin/content?semester=全部&page_size=50",
            headers=auth_headers(),
        )
        assert all_semesters.status_code == 200
        assert all_semesters.json()["total"] == 13

        bad_type = client.get(
            "/api/v1/admin/content?subject=math&content_type=poem",
            headers=auth_headers(),
        )
        assert bad_type.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_content_detail_update_and_delete():
    db = FakeSession()
    db.rows[MathWordProblem] = [make_math_problem(1)]
    db.column_rows[("Grade.id", "Grade.grade_number", "Grade.display_name")] = [
        (1, 1, "一年级"),
    ]
    client = with_database(db)
    try:
        detail = client.get("/api/v1/admin/content/math/word_problem/1", headers=auth_headers())
        assert detail.status_code == 200
        assert detail.json()["fields"]["stem"].startswith("小明有 1 个苹果")

        updated = client.patch(
            "/api/v1/admin/content/math/word_problem/1",
            headers=auth_headers(),
            json={
                "fields": {
                    "stem": "更新后的题干",
                    "answer": "42",
                    "status": "review",
                    "rights_basis": "用户提供",
                    "source_note": "用户上传",
                }
            },
        )
        assert updated.status_code == 200
        body = updated.json()
        assert body["fields"]["stem"] == "更新后的题干"
        assert body["fields"]["answer"] == "42"
        assert body["status"] == "review"
        assert body["rights_basis"] == "用户提供"
        assert len(db.rows[ContentAuditLog]) == 1
        assert len(db.rows[AdminAuditLog]) == 1

        bad_provenance = client.patch(
            "/api/v1/admin/content/math/word_problem/1",
            headers=auth_headers(),
            json={"fields": {"rights_basis": "随便写的"}},
        )
        assert bad_provenance.status_code == 422

        deleted = client.delete("/api/v1/admin/content/math/word_problem/1", headers=auth_headers())
        assert deleted.status_code == 200
        assert deleted.json()["deleted"] is True
        assert db.rows[MathWordProblem] == []

        missing = client.get("/api/v1/admin/content/math/word_problem/1", headers=auth_headers())
        assert missing.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_users_list_returns_profile_and_activity_counts():
    db = FakeSession()
    now = datetime.now(timezone.utc)
    users = [
        User(
            id=1,
            client_id_hash="hash-1",
            nickname=None,
            gender="女",
            age=9,
            region="山东 济南",
            device_model="Xiaomi 14",
            status="active",
            created_at=now,
            last_active_at=now,
        ),
        User(
            id=2,
            client_id_hash="hash-2",
            nickname="小明",
            gender=None,
            age=None,
            region=None,
            device_model=None,
            status="active",
            created_at=now - timedelta(days=1),
            last_active_at=None,
        ),
    ]
    db.user_rows = [(users[0], 5, 3), (users[1], 0, 0)]
    client = with_database(db)
    try:
        response = client.get("/api/v1/admin/users?page=1&page_size=10", headers=auth_headers())
        assert response.status_code == 200
        body = response.json()
        assert body["total"] == 2
        assert body["page"] == 1
        assert body["page_size"] == 10
        assert body["pages"] == 1
        first = body["items"][0]
        assert first["user_label"] == "用户 0001"
        assert first["gender"] == "女"
        assert first["age"] == 9
        assert first["region"] == "山东 济南"
        assert first["device_model"] == "Xiaomi 14"
        assert first["visit_count"] == 5
        assert first["print_count"] == 3
        second = body["items"][1]
        assert second["user_label"] == "小明"
        assert second["gender"] == "未设置"
        assert second["region"] == "未填写"
        assert second["device_model"] == "未知设备"

        sorted_response = client.get(
            "/api/v1/admin/users?sort_by=visit_count&sort_order=desc",
            headers=auth_headers(),
        )
        assert sorted_response.status_code == 200
        assert sorted_response.json()["sort_by"] == "visit_count"

        invalid_sort = client.get("/api/v1/admin/users?sort_by=password", headers=auth_headers())
        assert invalid_sort.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_admin_ops_requires_permission():
    db = FakeSession(permissions=set())
    client = with_database(db)
    try:
        response = client.get("/api/v1/admin/overview", headers=auth_headers())
        assert response.status_code == 403
        unauthenticated = client.get("/api/v1/admin/overview")
        assert unauthenticated.status_code == 401
    finally:
        app.dependency_overrides.clear()
