from app.core.password import hash_password, verify_password


def test_password_hash_is_not_plaintext_and_verifies():
    password = "A-strong-test-password-2026"
    hashed = hash_password(password)
    assert hashed != password
    assert verify_password(password, hashed)
    assert not verify_password("wrong-password", hashed)
