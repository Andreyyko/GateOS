"""Password hashing unit tests (no DB)."""

from app.core.security import hash_password, hash_pin, verify_password, verify_pin


def test_password_hash_roundtrip() -> None:
    hashed = hash_password("SecurePass1!")
    assert hashed != "SecurePass1!"
    assert verify_password("SecurePass1!", hashed)
    assert not verify_password("wrong", hashed)


def test_pin_hash_roundtrip() -> None:
    hashed = hash_pin("482910")
    assert hashed != "482910"
    assert verify_pin("482910", hashed)
    assert not verify_pin("000000", hashed)
