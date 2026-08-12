from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import logging

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import (
    IntegrationContractError,
    IntegrationInstitutionNotFoundError,
    IntegrationPersistenceError,
    SuspiciousInstitutionSnapshotError,
)
from app.integrations.tvet_prime_client import (
    TvetPrimeClient,
    TvetPrimeDepartment,
    TvetPrimeInstitution,
)
from app.models.department import Department
from app.models.institution import Institution
from app.utils.validators import normalize_institution_domain
from app.services.audit_service import AuditActor, record_event


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class InstitutionSyncResult:
    created: int
    updated: int
    activated: int
    deactivated: int
    synchronized_at: datetime


@dataclass(frozen=True)
class DepartmentCacheResult:
    departments: list[Department]
    refreshed: bool
    synchronized_at: datetime | None
    expires_at: datetime | None


def sync_institutions(
    db: Session, client: TvetPrimeClient, *, request_id: str, actor: AuditActor | None = None
) -> InstitutionSyncResult:
    remote_institutions = client.institutions(request_id=request_id)
    if not remote_institutions:
        logger.warning(
            "institution_sync_rejected",
            extra={
                "request_id": request_id,
                "outcome": "rejected",
                "error_category": "suspicious_empty_institution_snapshot",
            },
        )
        raise SuspiciousInstitutionSnapshotError()

    by_domain = _unique_institutions(remote_institutions)
    synchronized_at = datetime.now(UTC)
    created = updated = activated = deactivated = 0

    try:
        existing = {row.domain: row for row in db.scalars(select(Institution)).all()}
        for domain, remote in by_domain.items():
            institution = existing.get(domain)
            if institution is None:
                db.add(
                    Institution(
                        name=remote.name,
                        domain=domain,
                        is_active=True,
                        last_seen_at=synchronized_at,
                        last_synced_at=synchronized_at,
                    )
                )
                created += 1
                continue

            if institution.name != remote.name:
                institution.name = remote.name
                updated += 1
            if not institution.is_active:
                institution.is_active = True
                activated += 1
            institution.last_seen_at = synchronized_at
            institution.last_synced_at = synchronized_at

        returned_domains = set(by_domain)
        for domain, institution in existing.items():
            if domain not in returned_domains:
                if institution.is_active:
                    institution.is_active = False
                    deactivated += 1
                institution.last_synced_at = synchronized_at

        if actor is not None:
            record_event(
                db,
                actor=actor,
                action="institutions_synced",
                entity_type="institution_sync",
                entity_id=None,
                entity_label="TVET Prime institution synchronization",
                details={
                    "created_count": created,
                    "updated_count": updated,
                    "activated_count": activated,
                    "deactivated_count": deactivated,
                },
            )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception(
            "institution_sync_failed",
            extra={"request_id": request_id, "error_category": "database_error"},
        )
        raise IntegrationPersistenceError() from None

    logger.info(
        "institution_sync_completed",
        extra={
            "request_id": request_id,
            "outcome": "success",
            "created_count": created,
            "updated_count": updated,
            "activated_count": activated,
            "deactivated_count": deactivated,
        },
    )
    return InstitutionSyncResult(
        created=created,
        updated=updated,
        activated=activated,
        deactivated=deactivated,
        synchronized_at=synchronized_at,
    )


def list_institutions(db: Session, *, include_inactive: bool = True) -> list[Institution]:
    statement = select(Institution).order_by(Institution.name, Institution.id)
    if not include_inactive:
        statement = statement.where(Institution.is_active.is_(True))
    try:
        return list(db.scalars(statement).all())
    except SQLAlchemyError:
        db.rollback()
        logger.exception(
            "institution_list_failed", extra={"error_category": "database_error"}
        )
        raise IntegrationPersistenceError() from None


def get_institution(db: Session, institution_id: int) -> Institution:
    try:
        institution = db.get(Institution, institution_id)
    except SQLAlchemyError:
        db.rollback()
        logger.exception(
            "institution_detail_failed", extra={"error_category": "database_error"}
        )
        raise IntegrationPersistenceError() from None
    if institution is None:
        raise IntegrationInstitutionNotFoundError(local=True)
    return institution


def get_departments(
    db: Session,
    client: TvetPrimeClient,
    *,
    institution_id: int,
    request_id: str,
    cache_hours: int = 24,
    force_refresh: bool = False,
    actor: AuditActor | None = None,
) -> DepartmentCacheResult:
    institution = get_institution(db, institution_id)
    now = datetime.now(UTC)
    synchronized_at = _as_utc(institution.departments_synced_at)
    expires_at = synchronized_at + timedelta(hours=cache_hours) if synchronized_at else None

    if (
        not force_refresh
        and synchronized_at is not None
        and expires_at is not None
        and expires_at > now
    ):
        return _cached_departments(db, institution_id, synchronized_at, expires_at)

    if not institution.is_active and not force_refresh:
        return _cached_departments(db, institution_id, synchronized_at, expires_at)

    domain = institution.domain
    db.rollback()  # End the read transaction before waiting on the external service.
    remote_departments = client.departments(domain=domain, request_id=request_id)
    by_external_id = _unique_departments(remote_departments)
    synchronized_at = datetime.now(UTC)

    try:
        institution = get_institution(db, institution_id)
        existing = {
            row.external_id: row
            for row in db.scalars(
                select(Department).where(Department.institution_id == institution_id)
            ).all()
        }

        for external_id, remote in by_external_id.items():
            department = existing.get(external_id)
            if department is None:
                db.add(
                    Department(
                        institution_id=institution_id,
                        external_id=external_id,
                        name=remote.name,
                        is_active=True,
                        last_synced_at=synchronized_at,
                    )
                )
                continue
            department.name = remote.name
            department.is_active = True
            department.last_synced_at = synchronized_at

        returned_ids = set(by_external_id)
        for external_id, department in existing.items():
            if external_id not in returned_ids:
                department.is_active = False
                department.last_synced_at = synchronized_at

        institution.departments_synced_at = synchronized_at
        if actor is not None and force_refresh:
            record_event(
                db,
                actor=actor,
                action="institution_departments_refreshed",
                entity_type="institution",
                entity_id=institution.id,
                entity_label=institution.name,
                details={"department_count": len(by_external_id)},
            )
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.exception(
            "department_refresh_failed",
            extra={
                "request_id": request_id,
                "institution_domain": domain,
                "error_category": "database_error",
            },
        )
        raise IntegrationPersistenceError() from None

    expires_at = synchronized_at + timedelta(hours=cache_hours)
    return _cached_departments(db, institution_id, synchronized_at, expires_at, refreshed=True)


def _cached_departments(
    db: Session,
    institution_id: int,
    synchronized_at: datetime | None,
    expires_at: datetime | None,
    *,
    refreshed: bool = False,
) -> DepartmentCacheResult:
    try:
        departments = list(
            db.scalars(
                select(Department)
                .where(
                    Department.institution_id == institution_id,
                    Department.is_active.is_(True),
                )
                .order_by(Department.name, Department.id)
            ).all()
        )
    except SQLAlchemyError:
        db.rollback()
        logger.exception(
            "department_list_failed", extra={"error_category": "database_error"}
        )
        raise IntegrationPersistenceError() from None
    return DepartmentCacheResult(
        departments=departments,
        refreshed=refreshed,
        synchronized_at=synchronized_at,
        expires_at=expires_at,
    )


def _unique_institutions(
    remote_institutions: list[TvetPrimeInstitution],
) -> dict[str, TvetPrimeInstitution]:
    result: dict[str, TvetPrimeInstitution] = {}
    for remote in remote_institutions:
        domain = normalize_institution_domain(remote.domain)
        if domain in result:
            raise IntegrationContractError(code="duplicate_institution_domain")
        result[domain] = remote
    return result


def _unique_departments(
    remote_departments: list[TvetPrimeDepartment],
) -> dict[int, TvetPrimeDepartment]:
    result: dict[int, TvetPrimeDepartment] = {}
    for remote in remote_departments:
        if remote.external_id in result:
            raise IntegrationContractError(code="duplicate_department_id")
        result[remote.external_id] = remote
    return result


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
