from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.security import hash_password, verify_password
from app.models.admin_user import AdminUser
from app.services.audit_service import AuditActor, record_event
from app.services.auth_service import normalize_email, validate_admin_password


def list_admin_users(
    db: Session, *, search: str | None, status: str, page: int, page_size: int
) -> tuple[list[AdminUser], int]:
    conditions = []
    if search and search.strip():
        phrase = f"%{search.strip().lower()}%"
        conditions.append(
            func.lower(AdminUser.full_name).like(phrase) | func.lower(AdminUser.email).like(phrase)
        )
    if status == "active":
        conditions.append(AdminUser.is_active.is_(True))
    elif status == "inactive":
        conditions.append(AdminUser.is_active.is_(False))
    statement = select(AdminUser)
    count_statement = select(func.count(AdminUser.id))
    if conditions:
        statement = statement.where(*conditions)
        count_statement = count_statement.where(*conditions)
    total = int(db.scalar(count_statement) or 0)
    users = list(
        db.scalars(
            statement.order_by(AdminUser.full_name.asc(), AdminUser.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return users, total


def get_admin_user(db: Session, user_id: int, *, for_update: bool = False) -> AdminUser:
    statement = select(AdminUser).where(AdminUser.id == user_id)
    if for_update:
        statement = statement.with_for_update()
    user = db.scalar(statement)
    if user is None:
        raise SurveyError("admin_user_not_found", "Administrator not found.", 404)
    return user


def _duplicate_email(db: Session, email: str, *, exclude_id: int | None = None) -> bool:
    statement = select(AdminUser.id).where(func.lower(AdminUser.email) == email)
    if exclude_id is not None:
        statement = statement.where(AdminUser.id != exclude_id)
    return db.scalar(statement.limit(1)) is not None


def create_admin_user(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
    actor: AuditActor,
    legacy_superuser: bool,
) -> AdminUser:
    normalized_email = normalize_email(email)
    validate_admin_password(password)
    if _duplicate_email(db, normalized_email):
        raise SurveyError("admin_email_conflict", "An administrator already uses that email address.", 409)
    user = AdminUser(
        full_name=full_name.strip(),
        email=normalized_email,
        password_hash=hash_password(password),
        is_active=True,
        is_superuser=legacy_superuser,
        auth_version=1,
    )
    try:
        db.add(user)
        db.flush()
        record_event(
            db,
            actor=actor,
            action="admin_created",
            entity_type="admin_user",
            entity_id=user.id,
            entity_label=user.full_name,
            details={"is_active": True},
        )
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError:
        db.rollback()
        raise SurveyError("admin_email_conflict", "An administrator already uses that email address.", 409) from None
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("admin_user_create_failed", "Administrator could not be created.", 500) from None


def update_admin_user(
    db: Session,
    user_id: int,
    *,
    full_name: str | None,
    email: str | None,
    actor: AuditActor,
) -> AdminUser:
    user = get_admin_user(db, user_id, for_update=True)
    changed_fields: list[str] = []
    if full_name is not None and user.full_name != full_name.strip():
        user.full_name = full_name.strip()
        changed_fields.append("full_name")
    if email is not None:
        normalized_email = normalize_email(email)
        if _duplicate_email(db, normalized_email, exclude_id=user.id):
            raise SurveyError("admin_email_conflict", "An administrator already uses that email address.", 409)
        if user.email != normalized_email:
            user.email = normalized_email
            changed_fields.append("email")
    if not changed_fields:
        raise SurveyError("admin_update_empty", "No administrator details changed.", 422)
    try:
        record_event(
            db,
            actor=actor,
            action="admin_profile_updated",
            entity_type="admin_user",
            entity_id=user.id,
            entity_label=user.full_name,
            details={"changed_fields": changed_fields},
        )
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError:
        db.rollback()
        raise SurveyError("admin_email_conflict", "An administrator already uses that email address.", 409) from None
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("admin_user_update_failed", "Administrator could not be updated.", 500) from None


def set_admin_active(
    db: Session,
    user_id: int,
    *,
    is_active: bool,
    actor: AuditActor,
) -> AdminUser:
    if not is_active and user_id == actor.admin_id:
        raise SurveyError("admin_self_deactivation_forbidden", "You cannot deactivate your own administrator account.", 409)

    # Lock all active accounts before deciding whether a deactivation leaves one usable account.
    active_users = list(
        db.scalars(select(AdminUser).where(AdminUser.is_active.is_(True)).with_for_update()).all()
    )
    user = next((item for item in active_users if item.id == user_id), None)
    if user is None:
        user = get_admin_user(db, user_id, for_update=True)
    if user.is_active == is_active:
        code = "admin_already_active" if is_active else "admin_already_inactive"
        raise SurveyError(code, "Administrator already has that status.", 409)
    if not is_active and len(active_users) <= 1:
        raise SurveyError(
            "admin_last_active_required",
            "At least one active administrator must remain available.",
            409,
        )

    previous_active = user.is_active
    user.is_active = is_active
    user.auth_version += 1
    action = "admin_activated" if is_active else "admin_deactivated"
    try:
        record_event(
            db,
            actor=actor,
            action=action,
            entity_type="admin_user",
            entity_id=user.id,
            entity_label=user.full_name,
            details={"previous_active": previous_active, "is_active": is_active},
        )
        db.commit()
        db.refresh(user)
        return user
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("admin_status_update_failed", "Administrator status could not be updated.", 500) from None


def change_admin_password(
    db: Session,
    user_id: int,
    *,
    current_password: str | None,
    new_password: str,
    actor: AuditActor,
) -> tuple[AdminUser, bool]:
    user = get_admin_user(db, user_id, for_update=True)
    self_changed = user.id == actor.admin_id
    if self_changed:
        if not current_password or not verify_password(current_password, user.password_hash):
            raise SurveyError("admin_current_password_invalid", "Current password is incorrect.", 422)
    validate_admin_password(new_password)
    user.password_hash = hash_password(new_password)
    user.password_changed_at = datetime.now(UTC)
    user.auth_version += 1
    try:
        record_event(
            db,
            actor=actor,
            action="admin_password_changed",
            entity_type="admin_user",
            entity_id=user.id,
            entity_label=user.full_name,
            details={"change_kind": "self_change" if self_changed else "admin_reset"},
        )
        db.commit()
        db.refresh(user)
        return user, self_changed
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("admin_password_update_failed", "Administrator password could not be updated.", 500) from None
