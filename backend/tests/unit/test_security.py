import pytest

from app.core.security import (
    InvalidTokenError,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_hash_round_trip() -> None:
    password = "correct horse battery staple"
    password_hash = hash_password(password)

    assert password_hash != password
    assert verify_password(password, password_hash)
    assert not verify_password("wrong password", password_hash)


def test_password_hash_supports_long_unicode_passwords() -> None:
    password = "survey-🔒-" * 30
    assert verify_password(password, hash_password(password))


def test_access_token_round_trip_and_type_check() -> None:
    token = create_token("42", "access")
    payload = decode_token(token, "access")

    assert payload["sub"] == "42"
    assert payload["type"] == "access"

    with pytest.raises(InvalidTokenError):
        decode_token(token, "refresh")
