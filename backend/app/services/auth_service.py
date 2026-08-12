from datetime import UTC, datetime
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.security import create_token, hash_password, verify_password
from app.models.admin_user import AdminUser


def normalize_email(email: str) -> str:
    return email.strip().lower()


def password_policy_violations(password: str) -> list[str]:
    """Return stable, user-safe policy failures without ever logging the password."""
    failures: list[str] = []
    if not 12 <= len(password) <= 128:
        failures.append("between 12 and 128 characters")
    if not re.search(r"[A-Z]", password):
        failures.append("an uppercase letter")
    if not re.search(r"[a-z]", password):
        failures.append("a lowercase letter")
    if not re.search(r"\d", password):
        failures.append("a number")
    if not re.search(r"[^A-Za-z0-9]", password):
        failures.append("a symbol")
    return failures


def validate_admin_password(password: str) -> None:
    if password_policy_violations(password):
        raise SurveyError(
            "admin_password_invalid",
            "Password must be 12–128 characters and include uppercase, lowercase, number, and symbol characters.",
            422,
        )


def authenticate_admin(db: Session, email: str, password: str) -> AdminUser | None:
    user = db.scalar(
        select(AdminUser).where(func.lower(AdminUser.email) == normalize_email(email))
    )
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        return None

    user.last_login_at = datetime.now(UTC)
    db.commit()
    db.refresh(user)
    return user


def get_admin_by_id(db: Session, user_id: int) -> AdminUser | None:
    return db.get(AdminUser, user_id)


def issue_token_pair(user: AdminUser) -> tuple[str, str]:
    subject = str(user.id)
    return (
        create_token(subject, "access", auth_version=user.auth_version),
        create_token(subject, "refresh", auth_version=user.auth_version),
    )


def create_seed_admin(
    db: Session, *, email: str, password: str, full_name: str
) -> tuple[AdminUser, bool]:
    validate_admin_password(password)
    normalized_email = normalize_email(email)
    existing = db.scalar(
        select(AdminUser).where(func.lower(AdminUser.email) == normalized_email)
    )
    if existing is not None:
        return existing, False

    user = AdminUser(
        email=normalized_email,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        is_active=True,
        is_superuser=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user, True
