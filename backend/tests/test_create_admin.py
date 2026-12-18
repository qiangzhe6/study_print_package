import pytest

from app.core.password import verify_password
from app.models.models import Admin, Role
from scripts.create_admin import provision_admin


class FakeQuery:
    def __init__(self, rows):
        self.rows = rows

    def filter_by(self, **criteria):
        self.rows = [
            row for row in self.rows
            if all(getattr(row, key, None) == value for key, value in criteria.items())
        ]
        return self

    def first(self):
        return self.rows[0] if self.rows else None


class FakeSession:
    def __init__(self):
        self.rows = {
            Admin: [],
            Role: [Role(id=9, role_code="content_admin", role_name="内容管理员")],
        }
        self.committed = False

    def query(self, model):
        return FakeQuery(self.rows[model])

    def add(self, row):
        self.rows.setdefault(type(row), []).append(row)

    def commit(self):
        self.committed = True

    def rollback(self):
        pass


def test_provision_admin_hashes_password_and_assigns_existing_role():
    db = FakeSession()
    admin = provision_admin(db, "teacher.editor", "a-long-password-for-tests", "content_admin")

    assert db.committed
    assert admin.username == "teacher.editor"
    assert admin.role_id == 9
    assert admin.password_hash != "a-long-password-for-tests"
    assert verify_password("a-long-password-for-tests", admin.password_hash)


@pytest.mark.parametrize(
    ("username", "password", "role", "message"),
    [
        ("ab", "a-long-password-for-tests", "content_admin", "用户名"),
        ("teacher", "short", "content_admin", "密码长度"),
        ("LongUsername", "LongUsername", "content_admin", "不能与用户名相同"),
        ("teacher", "a-long-password-for-tests", "unknown", "角色无效"),
    ],
)
def test_provision_admin_rejects_invalid_input(username, password, role, message):
    with pytest.raises(ValueError, match=message):
        provision_admin(FakeSession(), username, password, role)
