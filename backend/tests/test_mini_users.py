from fastapi.testclient import TestClient

from app.db import get_db
from app.main import app
from app.models.models import MiniUserVisit, PrintJob, User
from app.services.user_tracking import hash_client_id


class FakeQuery:
    def __init__(self, rows):
        self.rows = list(rows)

    def filter_by(self, **criteria):
        self.rows = [
            row
            for row in self.rows
            if all(getattr(row, key, None) == value for key, value in criteria.items())
        ]
        return self

    def filter(self, *criteria):
        # Only simple equality/IN filters are needed for these tests.
        for criterion in criteria:
            left = getattr(criterion, "left", None)
            right = getattr(criterion, "right", None)
            if left is None:
                continue
            name = getattr(left, "name", None)
            if name is None:
                continue
            if hasattr(right, "value"):
                value = right.value
                if isinstance(value, (list, tuple, set)):
                    self.rows = [row for row in self.rows if getattr(row, name, None) in value]
                else:
                    self.rows = [row for row in self.rows if getattr(row, name, None) == value]
        return self

    def order_by(self, *_args, **_kwargs):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def all(self):
        return self.rows

    def count(self):
        return len(self.rows)


class FakeSession:
    def __init__(self):
        self.rows = {User: [], MiniUserVisit: [], PrintJob: []}
        self.next_id = 1

    def query(self, model):
        return FakeQuery(self.rows.get(model, []))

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


def with_database(db):
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app)


def test_visit_creates_anonymous_user_and_counts_visits():
    db = FakeSession()
    client = with_database(db)
    try:
        first = client.post(
            "/api/v1/mini/users/visit",
            json={"client_id": "client-abc-123456", "device_model": "Xiaomi 14"},
        )
        assert first.status_code == 200
        body = first.json()
        assert body["visit_count"] == 1
        assert body["print_count"] == 0
        assert body["device_model"] == "Xiaomi 14"
        assert len(db.rows[User]) == 1
        assert db.rows[User][0].client_id_hash == hash_client_id("client-abc-123456")
        assert db.rows[User][0].client_id_hash != "client-abc-123456"

        second = client.post(
            "/api/v1/mini/users/visit",
            json={"client_id": "client-abc-123456", "device_model": "Xiaomi 14"},
        )
        assert second.status_code == 200
        assert second.json()["visit_count"] == 2
        assert len(db.rows[User]) == 1
        assert len(db.rows[MiniUserVisit]) == 2
    finally:
        app.dependency_overrides.clear()


def test_profile_update_and_fetch():
    db = FakeSession()
    client = with_database(db)
    try:
        saved = client.post(
            "/api/v1/mini/users/profile",
            json={
                "client_id": "client-profile-123456",
                "gender": "女",
                "age": 9,
                "region": "山东 济南",
                "device_model": "iPhone 15",
            },
        )
        assert saved.status_code == 200
        body = saved.json()
        assert body["gender"] == "女"
        assert body["age"] == 9
        assert body["region"] == "山东 济南"
        assert body["device_model"] == "iPhone 15"

        fetched = client.get(
            "/api/v1/mini/users/profile",
            params={"client_id": "client-profile-123456"},
        )
        assert fetched.status_code == 200
        assert fetched.json()["region"] == "山东 济南"
        assert fetched.json()["visit_count"] == 0

        cleared = client.post(
            "/api/v1/mini/users/profile",
            json={"client_id": "client-profile-123456", "gender": None, "age": None, "region": ""},
        )
        assert cleared.status_code == 200
        assert cleared.json()["gender"] is None
        assert cleared.json()["age"] is None
        assert cleared.json()["region"] is None
    finally:
        app.dependency_overrides.clear()


def test_profile_rejects_invalid_values_and_unknown_client_is_empty():
    db = FakeSession()
    client = with_database(db)
    try:
        bad_gender = client.post(
            "/api/v1/mini/users/profile",
            json={"client_id": "client-invalid-123456", "gender": "未知"},
        )
        assert bad_gender.status_code == 422
        bad_age = client.post(
            "/api/v1/mini/users/profile",
            json={"client_id": "client-invalid-123456", "age": 200},
        )
        assert bad_age.status_code == 422

        unknown = client.get(
            "/api/v1/mini/users/profile",
            params={"client_id": "client-unknown-123456"},
        )
        assert unknown.status_code == 200
        assert unknown.json()["visit_count"] == 0
        assert unknown.json()["print_count"] == 0
    finally:
        app.dependency_overrides.clear()


def test_print_request_header_attributes_print_job_to_user():
    db = FakeSession()
    client = with_database(db)
    try:
        payload = {
            "title": "测试口算",
            "grade": "三年级",
            "questions": [
                {"number": 1, "operation": "add", "left": 12, "right": 8, "answer": 20, "remainder": 0},
            ],
            "include_answer_sheet": True,
        }
        created = client.post(
            "/api/v1/prints",
            json=payload,
            headers={"X-Client-Id": "client-print-123456"},
        )
        assert created.status_code == 200
        assert len(db.rows[User]) == 1
        assert len(db.rows[PrintJob]) == 1
        job = db.rows[PrintJob][0]
        assert job.user_id == db.rows[User][0].id
        assert job.content_type == "math_oral"
        assert job.settings_json["subject"] == "math"
    finally:
        app.dependency_overrides.clear()
