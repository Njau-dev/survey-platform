from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass

from app.core.exceptions import SurveyError
from app.core.survey import IdentifierType


EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


@dataclass(frozen=True)
class ClassifiedIdentifier:
    identifier_type: str
    value: str


def classify_and_normalize_identifier(value: str) -> ClassifiedIdentifier:
    """Trim outer whitespace only; alphabetic casing is identity-significant."""
    normalized = value.strip()
    if not normalized or len(normalized) > 320 or any(ord(char) < 32 for char in normalized):
        raise SurveyError(
            "identifier_invalid",
            "Enter the email address or admission number exactly as it appears in TVET Prime.",
            422,
        )
    if "@" in normalized:
        if not EMAIL_PATTERN.fullmatch(normalized):
            raise SurveyError(
                "identifier_invalid",
                "Enter the email address exactly as it appears in TVET Prime.",
                422,
            )
        identifier_type = IdentifierType.EMAIL.value
    else:
        identifier_type = IdentifierType.ADMISSION_NUMBER.value
    return ClassifiedIdentifier(identifier_type=identifier_type, value=normalized)


def identifier_hmac(
    *,
    secret: str,
    campaign_institution_id: int,
    institution_domain: str,
    identifier_type: str,
    normalized_identifier: str,
) -> str:
    if not secret:
        raise RuntimeError("IDENTIFIER_HASH_SECRET is required")
    canonical = json.dumps(
        [
            "tvet-prime-participant-hmac-v1",
            campaign_institution_id,
            institution_domain,
            identifier_type,
            normalized_identifier,
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), canonical, hashlib.sha256).hexdigest()


def hash_opaque_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
