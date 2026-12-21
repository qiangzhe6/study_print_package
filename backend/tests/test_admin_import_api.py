import io
from datetime import datetime, timezone

import openpyxl
from fastapi.testclient import TestClient

from app.core.password import hash_password
from app.db import get_db
from app.main import app
from app.models.models import (
    Admin,
    AdminAuditLog,
    ChineseItem,
    EnglishExercise,
    EnglishItem,
    Grade,
    ImportJob,
    MathWordProblem,
    ReadingPassage,
    ReadingQuestion,
    Role,
    RolePermission,
    SourceFile,
    StagingRecord,
    Subject,
    V12Content,
    V12ContentGrade,
    V12MathGenerationRule,
    WritingTask,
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

    def delete(self, row):
        rows = self.rows.get(type(row), [])
        if row in rows:
            rows.remove(row)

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


def test_v12_math_import_skips_description_rows_and_uses_v12_field_mapping(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.parsers.v12_math_parsers import V12_MATH_SHEETS

    workbook = openpyxl.Workbook()
    rows_by_sheet = {
        "数学_应用题": ["MATH-001", "数学", "1年级", "应用题", "加法", "基础", "小明有3个苹果又买2个，一共有多少个？", "5个", "10", 5, True, "原创", "", "原创"],
        "数学_思维综合题": ["MIND-001", "1年级", "思维题", "规律", "基础", "找规律", "1,2,3", "", 5, True, "原创", "", "原创"],
        "数学_生成规则": ["RULE-001", "1年级", "口算", "+,-", 0, 20, "1位", "", 1, "基础", False, 10, "整数答案", "题目去重"],
    }
    for index, (sheet_name, headers) in enumerate(V12_MATH_SHEETS.items()):
        sheet = workbook.active if index == 0 else workbook.create_sheet()
        sheet.title = sheet_name
        sheet.append(headers)
        sheet.append(["内容编号"] * len(headers))
        if sheet_name in rows_by_sheet:
            sheet.append(rows_by_sheet[sheet_name])
    buffer = io.BytesIO()
    workbook.save(buffer)

    db = authorized_session()
    app.dependency_overrides[get_db] = lambda: db
    monkeypatch.setattr(settings, "private_storage_dir", str(tmp_path))
    try:
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {login(client)}"}
        response = client.post(
            "/api/v1/admin/imports",
            headers=headers,
            data={
                "subject": "math",
                "content_type": "v12_math",
                "template_code": "v12_unified_math",
                "source_description": "V2.0数学资料",
                "rights_basis": "原创资料，已审核",
                "grade": "1",
            },
            files={"file": ("数学_1年级_基础资料与试卷.xlsx", buffer.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert response.status_code == 201, response.text
        result = response.json()
        assert result["total_rows"] == 3
        assert result["valid_rows"] == 3
        assert result["error_rows"] == 0
        assert [record["row_no"] for record in result["records"]] == [1, 2, 3]
        assert result["records"][0]["normalized_payload"]["question_text"].startswith("小明")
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


def test_batch_review_approves_selected_valid_records_and_updates_audit():
    db = authorized_session()
    job = ImportJob(id=1, source_file_id=1, subject_id=1, content_type="word_problem", status="review_required", total_rows=3, valid_rows=2, error_rows=1, created_at=datetime.now(timezone.utc))
    records = [
        StagingRecord(id=11, import_job_id=1, row_no=1, raw_payload={}, normalized_payload={}, validation_errors=[], review_status="pending"),
        StagingRecord(id=12, import_job_id=1, row_no=2, raw_payload={}, normalized_payload={}, validation_errors=[], review_status="pending"),
        StagingRecord(id=13, import_job_id=1, row_no=3, raw_payload={}, normalized_payload={}, validation_errors=[{"field": "stem", "message": "缺失"}], review_status="pending"),
    ]
    db.rows.update({ImportJob: [job], StagingRecord: records})
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {login(client)}"}
        response = client.post(
            "/api/v1/admin/imports/1/records/batch-review",
            headers=headers,
            json={"record_ids": [11, 12], "decision": "approved"},
        )
        assert response.status_code == 200, response.text
        assert response.json()["reviewed_count"] == 2
        assert records[0].review_status == records[1].review_status == "approved"
        assert records[0].reviewed_by == 1 and records[0].reviewed_at is not None
        assert job.status == "review_required"
        assert any(log.action == "import.records.batch_approved" for log in db.rows[AdminAuditLog])
    finally:
        app.dependency_overrides.clear()


def test_batch_review_rejects_approval_when_selection_has_validation_errors():
    db = authorized_session()
    job = ImportJob(id=1, source_file_id=1, subject_id=1, content_type="word_problem", status="review_required", total_rows=1, valid_rows=0, error_rows=1, created_at=datetime.now(timezone.utc))
    record = StagingRecord(id=11, import_job_id=1, row_no=1, raw_payload={}, normalized_payload={}, validation_errors=[{"field": "stem", "message": "缺失"}], review_status="pending")
    db.rows.update({ImportJob: [job], StagingRecord: [record]})
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {login(client)}"}
        response = client.post(
            "/api/v1/admin/imports/1/records/batch-review",
            headers=headers,
            json={"record_ids": [11], "decision": "approved"},
        )
        assert response.status_code == 422
        assert record.review_status == "pending"
        assert job.status == "review_required"
    finally:
        app.dependency_overrides.clear()


def test_admin_can_delete_import_and_disable_its_published_content():
    db = authorized_session()
    source = SourceFile(id=1, original_filename="math.xlsx", storage_key="/private/math.xlsx", file_hash="math-hash", source_description="原创资料", rights_basis="原创")
    job = ImportJob(id=1, source_file_id=1, subject_id=1, content_type="word_problem", template_code="math_word_problem_v11", status="published", total_rows=1, valid_rows=1, error_rows=0, created_at=datetime.now(timezone.utc))
    record = StagingRecord(id=1, import_job_id=1, row_no=3, raw_payload={}, normalized_payload={}, validation_errors=[], review_status="published")
    content = MathWordProblem(id=1, grade_id=3, question_type="应用题", stem="旧题目", rights_basis="原创", source_file_id=1, status="published")
    db.rows.update({SourceFile: [source], ImportJob: [job], StagingRecord: [record], MathWordProblem: [content]})
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {login(client)}"}
        response = client.delete("/api/v1/admin/imports/1", headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["disabled_published_content"] == 1
        assert content.status == "disabled"
        assert db.rows.get(ImportJob, []) == []
        assert db.rows.get(StagingRecord, []) == []
        assert any(log.action == "import.deleted" for log in db.rows[AdminAuditLog])
    finally:
        app.dependency_overrides.clear()


def test_admin_delete_refuses_published_batch_when_source_file_is_shared():
    db = authorized_session()
    source = SourceFile(id=1, original_filename="shared.xlsx", storage_key="/private/shared.xlsx", file_hash="shared-hash", source_description="原创资料", rights_basis="原创")
    jobs = [
        ImportJob(id=1, source_file_id=1, subject_id=1, content_type="word_problem", status="published", total_rows=1, valid_rows=1, error_rows=0, created_at=datetime.now(timezone.utc)),
        ImportJob(id=2, source_file_id=1, subject_id=1, content_type="word_problem", status="published", total_rows=1, valid_rows=1, error_rows=0, created_at=datetime.now(timezone.utc)),
    ]
    db.rows.update({SourceFile: [source], ImportJob: jobs, StagingRecord: [], MathWordProblem: []})
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {login(client)}"}
        response = client.delete("/api/v1/admin/imports/1", headers=headers)
        assert response.status_code == 409
        assert len(db.rows[ImportJob]) == 2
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

class ModelQuery:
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

    def limit(self, count):
        self.rows = self.rows[:count]
        return self

    def filter(self, *_args, **_kwargs):
        return self

    def all(self):
        return list(self.rows)

    def first(self):
        return self.rows[0] if self.rows else None


class ModelSession:
    def __init__(self, rows):
        self.rows = rows

    def query(self, model):
        return ModelQuery(self.rows.get(model, []))

    def close(self):
        pass


def _seed_v12_publish_job(db, job_id, source_id, subject_id, template_code, payloads):
    db.rows.setdefault(SourceFile, []).append(SourceFile(
        id=source_id,
        original_filename=f"{template_code}.xlsx",
        storage_key=f"private/{template_code}.xlsx",
        file_hash=f"{source_id:064d}",
        source_description="原创授权资料",
        rights_basis="已审核原创授权",
        uploader_admin_id=1,
    ))
    db.rows.setdefault(ImportJob, []).append(ImportJob(
        id=job_id,
        source_file_id=source_id,
        subject_id=subject_id,
        content_type=template_code,
        template_code=template_code,
        replace_existing=True,
        grade_id=1,
        status="approved",
        total_rows=len(payloads),
        valid_rows=len(payloads),
        error_rows=0,
        created_by=1,
        created_at=datetime.now(timezone.utc),
    ))
    for index, payload in enumerate(payloads):
        normalized = {**payload, "source_note": "原创授权资料", "rights_basis": "已审核原创授权"}
        db.rows.setdefault(StagingRecord, []).append(StagingRecord(
            id=job_id * 100 + index + 1,
            import_job_id=job_id,
            row_no=index + 1,
            raw_payload=normalized,
            normalized_payload=normalized,
            validation_errors=[],
            review_status="approved",
        ))


def test_v12_publish_syncs_legacy_tables_and_unlocks_mini_endpoints():
    db = authorized_session()
    _seed_v12_publish_job(db, 11, 101, 1, "v12_unified_math", [
        {
            "_v12_sheet": "数学_应用题",
            "content_code": "XA1_APP_001",
            "grade_scope": "一年级",
            "question_type": "生活应用题",
            "knowledge_points": "数的组成与加法",
            "difficulty": "基础",
            "question_text": "小明有5支铅笔，妈妈又买来3支。现在小明有多少支铅笔？",
            "answer_text": "8",
            "explanation": "5+3=8（支）。",
            "score": "5",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "数学_思维综合题",
            "content_code": "XA1_THK_001",
            "grade_scope": "一年级",
            "question_type": "思维训练",
            "knowledge_points": "数的规律",
            "difficulty": "进阶",
            "question_text": "按规律填数：2，4，6，8，__，__。",
            "answer_text": "10，12",
            "explanation": "每次增加2。",
            "score": "5",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "数学_生成规则",
            "rule_code": "XA1_RULE_001",
            "grade_scope": "一年级",
            "calculation_type": "20以内不进位加法",
            "operators": "+",
            "number_min": "0",
            "number_max": "20",
            "digit_scope": "个位和不进位",
            "denominator_scope": "不适用",
            "step_count": "1",
            "difficulty": "基础",
            "allow_parentheses": "否",
            "question_count_default": "20",
            "answer_rule": "a+b；结果不超过20",
            "dedup_rule": "按规范化表达式去重",
        },
    ])
    _seed_v12_publish_job(db, 21, 201, 2, "v12_unified_chinese", [
        {
            "_v12_sheet": "语文_生字",
            "content_code": "CN1-ZI-001",
            "character": "一",
            "radical": "一",
            "stroke_count": "1",
            "structure": "独体",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "语文_生字读音释义",
            "character_code": "CN1-ZI-001",
            "sense_no": "1",
            "pinyin": "yī",
            "meaning": "数目最小的正整数",
            "example_sentence": "一人",
            "is_polyphonic": "否",
        },
        {
            "_v12_sheet": "语文_词语",
            "content_code": "CN1-CI-001",
            "word": "太阳",
            "pinyin": "tài yáng",
            "meaning": "太阳系的中心天体。",
            "example_sentence": "太阳升起来了。",
            "applicable_grades": "1",
            "default_dictation_modes": "pinyin,parent_read",
        },
        {
            "_v12_sheet": "语文_成语",
            "content_code": "CN1-CY-001",
            "idiom": "一心一意",
            "pinyin": "yī xīn yī yì",
            "meaning": "形容做事专心。",
            "origin_story": "常用成语。",
            "example_sentence": "做作业要一心一意。",
            "applicable_grades": "1",
            "default_dictation_modes": "pinyin,parent_read",
        },
        {
            "_v12_sheet": "语文_古诗",
            "content_code": "CN1-GS-001",
            "title": "咏鹅",
            "author": "骆宾王",
            "dynasty": "唐",
            "body": "鹅，鹅，鹅，\n曲项向天歌。",
            "annotation": "曲：弯曲。",
            "translation": "白鹅弯着脖子朝天歌唱。",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "语文_课文重点",
            "content_code": "CN1-ZD-001",
            "lesson_title": "识字与书写",
            "key_points": "认识常见汉字，注意笔画和笔顺。",
            "key_words": "笔画、笔顺",
            "learning_objectives": "能规范书写常见汉字。",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "语文_语言运用题",
            "content_code": "CN1-LY-001",
            "question_type": "词语搭配",
            "knowledge_point": "词语搭配",
            "question_text": "选择合适的词语填空：一（ ）明月。",
            "answer": "轮",
            "explanation": "“轮”常用于月亮。",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "语文_阅读文章",
            "passage_code": "CN1-READ-001",
            "title": "春天的早晨",
            "body": "早晨，我推开窗户，看见小草变绿了。",
            "genre": "记叙文",
            "difficulty": "基础",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "语文_阅读问题",
            "question_code": "CN1-RQ-001-01",
            "passage_code": "CN1-READ-001",
            "question_no": "1",
            "question_type": "细节理解",
            "question_text": "短文中，早晨小草有什么变化？",
            "answer": "小草变绿了。",
            "explanation": "文中第一句直接写到小草变绿。",
            "score": "2",
        },
        {
            "_v12_sheet": "语文_作文任务",
            "content_code": "CN1-WR-001",
            "writing_type": "看图写话（观察类）",
            "topic": "我喜欢的植物",
            "requirements": "观察一种熟悉的植物，写出它的颜色和样子。",
            "reference_words": "绿叶、花朵",
            "reference_sentences": "我家有一盆……",
            "rubric": "内容具体；语句通顺。",
            "applicable_grades": "1",
        },
    ])
    _seed_v12_publish_job(db, 31, 301, 3, "v12_unified_english", [
        {
            "_v12_sheet": "英语_单词",
            "content_code": "E1W001",
            "word": "apple",
            "phonetic": "/ˈæp.əl/",
            "part_of_speech": "noun",
            "meaning_cn": "苹果",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "英语_短语",
            "content_code": "E1P001",
            "phrase": "stand up",
            "meaning_cn": "起立",
            "example_sentence": "Please stand up.",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "英语_句型",
            "content_code": "E1S001",
            "pattern_name": "自我介绍",
            "pattern_template": "My name is ____.",
            "example_sentence": "My name is Amy.",
            "meaning_cn": "我的名字叫……",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "英语_语法",
            "content_code": "E1G001",
            "grammar_point": "be动词 am",
            "explanation": "I 后面常用 am。",
            "example_sentence": "I am Lily.",
            "question_type": "单项选择",
            "question_text": "I ___ a pupil.",
            "answer_rule": "选择 am。",
            "acceptable_answers": "am",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "英语_阅读文章",
            "passage_code": "E1R001",
            "title": "My Cat",
            "body_en": "I have a cat. Its name is Mimi.",
            "body_cn": "我有一只猫。它的名字叫咪咪。",
            "topic": "动物",
            "difficulty": "基础",
            "applicable_grades": "1",
        },
        {
            "_v12_sheet": "英语_阅读问题",
            "question_code": "E1Q00101",
            "passage_code": "E1R001",
            "question_no": "1",
            "question_type": "选择",
            "question_text": "What animal does the child have?",
            "options": "A. A cat  B. A dog  C. A bird",
            "answer": "A",
            "acceptable_answers": "A cat",
            "explanation": "文中说 I have a cat。",
            "score": "1",
        },
        {
            "_v12_sheet": "英语_写作任务",
            "content_code": "E1T001",
            "writing_type": "字母与单词书写",
            "topic": "Write the letters A–F.",
            "requirements": "按正确笔顺描写并独立书写大写字母 A–F。",
            "reference_words": "A B C D E F",
            "rubric": "字母形态清晰；大小写规范。",
            "applicable_grades": "1",
        },
    ])
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        headers = {"Authorization": f"Bearer {login(client)}"}
        for job_id in (11, 21, 31):
            response = client.post(f"/api/v1/admin/imports/{job_id}/publish", headers=headers)
            assert response.status_code == 200, response.text
            assert response.json()["status"] == "published"

        assert len(db.rows[MathWordProblem]) == 2
        assert db.rows[MathWordProblem][0].stem.startswith("小明有5支铅笔")
        assert db.rows[MathWordProblem][0].answer == "8"
        assert db.rows[MathWordProblem][0].difficulty == "basic"
        assert db.rows[MathWordProblem][1].difficulty == "intermediate"
        assert len(db.rows[V12MathGenerationRule]) == 1

        chinese_items = db.rows[ChineseItem]
        by_chinese_type = {}
        for item in chinese_items:
            by_chinese_type.setdefault(item.item_type, []).append(item)
        assert len(by_chinese_type["character"]) == 1
        character = by_chinese_type["character"][0]
        assert character.content == "一"
        assert character.pinyin == "yī"
        assert "数目最小的正整数" in character.annotation
        assert len(by_chinese_type["word"]) == 2
        assert len(by_chinese_type["dictation"]) == 2
        assert len(by_chinese_type["poem"]) == 1
        assert len(by_chinese_type["article"]) == 2
        assert any(item.content == "太阳" for item in by_chinese_type["dictation"])

        english_items = db.rows[EnglishItem]
        assert {item.item_type for item in english_items} == {"word", "phrase", "sentence"}
        assert next(item for item in english_items if item.item_type == "word").english_text == "apple"
        assert len(db.rows[EnglishExercise]) == 1
        exercise = db.rows[EnglishExercise][0]
        assert exercise.exercise_type == "单项选择"
        assert exercise.answer == "am"

        assert len(db.rows[ReadingPassage]) == 2
        assert {item.passage_code for item in db.rows[ReadingPassage]} == {"CN1-READ-001", "E1R001"}
        assert len(db.rows[ReadingQuestion]) == 2
        assert len(db.rows[WritingTask]) == 2
        assert {item.title_or_prompt for item in db.rows[WritingTask]} == {"我喜欢的植物", "Write the letters A–F."}

        assert len(db.rows[V12Content]) == 19
        assert all(item.status == "published" for item in db.rows[V12Content])
        assert all(item.legacy_table and item.legacy_id for item in db.rows[V12Content])
        assert len(db.rows[V12ContentGrade]) == 19

        app.dependency_overrides[get_db] = lambda: ModelSession(db.rows)
        chinese_generate = client.post("/api/v1/chinese/generate", json={"grade": 1, "item_type": "character", "count": 10})
        assert chinese_generate.status_code == 200
        assert chinese_generate.json()["items"][0]["content"] == "一"
        assert chinese_generate.json()["items"][0]["pinyin"] == "yī"

        chinese_words = client.post("/api/v1/chinese/generate", json={"grade": 1, "item_type": "word", "count": 10})
        assert chinese_words.json()["total_available"] == 2

        english_generate = client.post("/api/v1/english/generate", json={"grade": 1, "item_type": "word", "count": 10})
        assert english_generate.status_code == 200
        assert english_generate.json()["items"][0]["english_text"] == "apple"

        math_generate = client.post("/api/v1/mini/math/word-problems/generate", json={"grade": 1, "count": 10})
        assert math_generate.status_code == 200
        assert math_generate.json()["total_available"] == 1
        assert math_generate.json()["question_type"] == "思维训练"

        reading = client.get("/api/v1/mini/reading/passages", params={"grade": 1})
        assert reading.status_code == 200
        assert reading.json()["total"] == 2

        exercises = client.get("/api/v1/mini/english/exercises", params={"grade": 1})
        assert exercises.status_code == 200
        assert exercises.json()["items"][0]["prompt"] == "I ___ a pupil."

        writing = client.get("/api/v1/mini/content", params={
            "subject": "chinese",
            "grade": 1,
            "content_type": "writing",
            "limit": 50,
        })
        assert writing.status_code == 200
        assert any(item["title_or_prompt"] == "我喜欢的植物" for item in writing.json()["items"])
    finally:
        app.dependency_overrides.clear()
