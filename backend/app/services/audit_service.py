from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.models.admin_user import AdminUser
from app.models.audit_log import AuditLog


@dataclass(frozen=True)
class AuditActor:
    admin_id: int
    full_name: str
    email: str
    request_id: str | None


def audit_actor(admin: AdminUser, request_id: str | None) -> AuditActor:
    return AuditActor(admin.id, admin.full_name, admin.email, request_id)


# Every payload is intentionally narrow. Do not replace this with arbitrary request metadata.
_DETAIL_KEYS: dict[str, frozenset[str]] = {
    "admin_created": frozenset({"is_active"}),
    "admin_profile_updated": frozenset({"changed_fields"}),
    "admin_activated": frozenset({"previous_active", "is_active"}),
    "admin_deactivated": frozenset({"previous_active", "is_active"}),
    "admin_password_changed": frozenset({"change_kind"}),
    "institutions_synced": frozenset({"created_count", "updated_count", "activated_count", "deactivated_count"}),
    "institution_departments_refreshed": frozenset({"department_count"}),
    "template_created": frozenset(),
    "template_updated": frozenset({"change_kind", "changed_fields"}),
    "template_builder_updated": frozenset({"operation"}),
    "template_duplicated": frozenset({"source_template_id"}),
    "template_deleted": frozenset(),
    "version_created": frozenset({"version_label", "source_version_id"}),
    "version_locked": frozenset({"version_label"}),
    "version_superseded": frozenset({"replacement_version_id"}),
    "version_deleted": frozenset({"version_label"}),
    "campaign_created": frozenset({"status", "survey_version_id"}),
    "campaign_updated": frozenset({"changed_fields"}),
    "campaign_deleted": frozenset(),
    "campaign_published": frozenset({"previous_status", "status"}),
    "campaign_paused": frozenset({"previous_status", "status"}),
    "campaign_resumed": frozenset({"previous_status", "status"}),
    "campaign_closed": frozenset({"previous_status", "status"}),
    "campaign_archived": frozenset({"previous_status", "status"}),
    "campaign_institutions_changed": frozenset({"added_count", "removed_count"}),
    "campaign_distribution_enabled": frozenset({"institution_id"}),
    "campaign_distribution_disabled": frozenset({"institution_id"}),
    "campaign_link_regenerated": frozenset({"institution_id"}),
    "csv_export_generated": frozenset({"row_count", "include_free_text"}),
    "audit_logs_cleared": frozenset({"deleted_count", "scope"}),
}


def _safe_details(action: str, details: dict[str, object] | None) -> dict[str, object] | None:
    allowed = _DETAIL_KEYS.get(action)
    if allowed is None:
        raise ValueError(f"Unknown audit action: {action}")
    if not details:
        return None
    if set(details) - allowed:
        raise ValueError(f"Unsafe audit metadata for {action}")
    for key, value in details.items():
        if isinstance(value, bool) or value is None:
            continue
        if isinstance(value, (int, float, str)) and len(str(value)) <= 255:
            continue
        if key == "changed_fields" and isinstance(value, list) and all(
            isinstance(item, str) and len(item) <= 64 for item in value
        ):
            continue
        raise ValueError(f"Unsafe audit metadata value for {action}.{key}")
    return details


def record_event(
    db: Session,
    *,
    actor: AuditActor,
    action: str,
    entity_type: str | None,
    entity_id: int | None,
    entity_label: str | None,
    details: dict[str, object] | None = None,
) -> AuditLog:
    event = AuditLog(
        actor_admin_id=actor.admin_id,
        actor_name_snapshot=actor.full_name,
        actor_email_snapshot=actor.email,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        entity_label=entity_label[:255] if entity_label else None,
        details_json=_safe_details(action, details),
        request_id=actor.request_id,
    )
    db.add(event)
    return event


def list_audit_logs(
    db: Session,
    *,
    page: int,
    page_size: int,
    actor_id: int | None = None,
    action: str | None = None,
    entity_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None,
) -> tuple[list[AuditLog], int]:
    statement = select(AuditLog)
    count_statement = select(func.count(AuditLog.id))
    conditions = []
    if actor_id is not None:
        conditions.append(AuditLog.actor_admin_id == actor_id)
    if action is not None:
        conditions.append(AuditLog.action == action)
    if entity_type is not None:
        conditions.append(AuditLog.entity_type == entity_type)
    if date_from is not None:
        conditions.append(AuditLog.created_at >= date_from)
    if date_to is not None:
        conditions.append(AuditLog.created_at <= date_to)
    if search and search.strip():
        phrase = f"%{search.strip().lower()}%"
        conditions.append(or_(func.lower(AuditLog.entity_label).like(phrase), func.lower(AuditLog.action).like(phrase)))
    if conditions:
        statement = statement.where(*conditions)
        count_statement = count_statement.where(*conditions)
    total = int(db.scalar(count_statement) or 0)
    records = list(db.scalars(
        statement.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        .offset((page - 1) * page_size).limit(page_size)
    ).all())
    return records, total


def get_audit_log(db: Session, event_id: int) -> AuditLog:
    event = db.get(AuditLog, event_id)
    if event is None:
        raise SurveyError("audit_log_not_found", "Audit event not found.", 404)
    return event


def clear_audit_logs(db: Session, *, actor: AuditActor) -> AuditLog:
    deleted_count = int(db.scalar(select(func.count(AuditLog.id))) or 0)
    db.execute(delete(AuditLog))
    db.flush()
    event = record_event(
        db,
        actor=actor,
        action="audit_logs_cleared",
        entity_type="audit_log",
        entity_id=None,
        entity_label="All existing audit records",
        details={"deleted_count": deleted_count, "scope": "all_existing"},
    )
    db.commit()
    db.refresh(event)
    return event
