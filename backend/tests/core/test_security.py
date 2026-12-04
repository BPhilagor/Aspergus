from app.core.security import (
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password,
)


def test_hash_password_uses_argon2_and_verifies() -> None:
    hashed = hash_password("secret-pass")
    assert hashed.startswith("$argon2")
    assert "secret-pass" not in hashed
    assert verify_password(hashed, "secret-pass")


def test_verify_password_rejects_wrong_password_and_garbage_hash() -> None:
    hashed = hash_password("secret-pass")
    assert not verify_password(hashed, "other")
    assert not verify_password("not-a-hash", "secret-pass")


def test_session_tokens_are_unique_and_hashed_deterministically() -> None:
    first, second = generate_session_token(), generate_session_token()
    assert first != second
    assert hash_session_token(first) == hash_session_token(first)
    assert hash_session_token(first) != first
