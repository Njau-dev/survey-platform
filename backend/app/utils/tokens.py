from __future__ import annotations

import base64
import hashlib
import re
import secrets
import unicodedata
from urllib.parse import urlparse

from cryptography.fernet import Fernet, InvalidToken


_NON_SLUG = re.compile(r"[^a-z0-9]+")
_PUBLIC_TOKEN_CIPHER_VERSION = "v1"
_PUBLIC_TOKEN_KEY_CONTEXT = b"tvet-prime-survey-public-link-v1\0"


def generate_public_token() -> str:
    """Return a URL-safe token containing 256 bits of randomness."""
    return secrets.token_urlsafe(32)


def hash_public_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def token_prefix(raw_token: str) -> str:
    return raw_token[:8]


def _public_token_cipher(app_secret: str) -> Fernet:
    if not app_secret:
        raise ValueError("APP_SECRET_KEY is required for public link encryption")
    derived_key = hashlib.sha256(
        _PUBLIC_TOKEN_KEY_CONTEXT + app_secret.encode("utf-8")
    ).digest()
    return Fernet(base64.urlsafe_b64encode(derived_key))


def encrypt_public_token(raw_token: str, *, app_secret: str) -> str:
    encrypted = _public_token_cipher(app_secret).encrypt(raw_token.encode("ascii")).decode("ascii")
    return f"{_PUBLIC_TOKEN_CIPHER_VERSION}.{encrypted}"


def decrypt_public_token(ciphertext: str, *, app_secret: str) -> str:
    version, separator, encrypted = ciphertext.partition(".")
    if separator != "." or version != _PUBLIC_TOKEN_CIPHER_VERSION or not encrypted:
        raise ValueError("Unsupported public token ciphertext")
    try:
        raw_token = _public_token_cipher(app_secret).decrypt(encrypted.encode("ascii")).decode("ascii")
    except (InvalidToken, UnicodeDecodeError, ValueError):
        raise ValueError("Invalid public token ciphertext") from None
    return raw_token


def slugify(value: str, *, fallback: str, max_length: int) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = _NON_SLUG.sub("-", normalized.lower()).strip("-")
    slug = slug[:max_length].rstrip("-")
    return slug or fallback


def campaign_slug(value: str) -> str:
    return slugify(value, fallback="campaign", max_length=150)


def institution_slug(domain: str) -> str:
    first_label = domain.split(".", 1)[0]
    return slugify(first_label, fallback="institution", max_length=80)


def build_public_url(
    *, base_url: str, campaign_slug_value: str, institution_slug_value: str, raw_token: str
) -> str:
    clean_base = base_url.strip().rstrip("/")
    parsed = urlparse(clean_base)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("SURVEY_PUBLIC_BASE_URL must be an absolute HTTP(S) URL")
    return f"{clean_base}/s/{campaign_slug_value}/{institution_slug_value}/{raw_token}"
