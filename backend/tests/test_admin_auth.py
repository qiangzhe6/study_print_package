from app.core.password import hash_password
from app.core.security import create_admin_token, decode_admin_token


def test_admin_token_role_and_type():
    token = create_admin_token(admin_id=1, role_code="super_admin")
    payload = decode_admin_token(token)
    assert payload["sub"] == "1"
    assert payload["role"] == "super_admin"


def test_password_hash_not_plaintext():
    value = "Administrator-Strong-2026"
    hashed = hash_password(value)
    assert hashed != value
