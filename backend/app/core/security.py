from datetime import UTC, datetime, timedelta
import hashlib
from typing import Any, Literal
from uuid import uuid4

import bcrypt
from jose import JWTError, jwt

from app.core.config import settings

TokenType = Literal["access", "refresh"]

class InvalidTokenError(ValueError):
    """Raised when a JWT is invalid, expired, or the wrong token type."""


def hash_password(password: str) -> str:
    # Pre-hashing avoids bcrypt's 72-byte limit while keeping a slow, salted hash at rest.
    password_digest = hashlib.sha256(password.encode("utf-8")).digest()
    return bcrypt.hashpw(password_digest, bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    password_digest = hashlib.sha256(password.encode("utf-8")).digest()
    try:
        return bcrypt.checkpw(password_digest, password_hash.encode("ascii"))
    except (TypeError, ValueError):
        return False


def create_token(subject: str, token_type: TokenType, *, auth_version: int = 1) -> str:
    now = datetime.now(UTC)
    if token_type == "access":
        expires_at = now + timedelta(minutes=settings.jwt_access_token_expire_minutes)
    else:
        expires_at = now + timedelta(days=settings.jwt_refresh_token_expire_days)

    payload: dict[str, Any] = {
        "sub": subject,
        "type": token_type,
        "iat": now,
        "exp": expires_at,
        "jti": uuid4().hex,
        "ver": auth_version,
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str, expected_type: TokenType) -> dict[str, Any]:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError as exc:
        raise InvalidTokenError("Invalid or expired token") from exc

    if payload.get("type") != expected_type or not payload.get("sub"):
        raise InvalidTokenError("Invalid token type")
    return payload
