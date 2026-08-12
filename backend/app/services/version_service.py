from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.survey import SEMANTIC_VERSION_PATTERN, VersionStatus
from app.models.survey_content_set import SurveyContentSet
from app.models.survey_template import SurveyTemplate
from app.models.survey_version import SurveyVersion
from app.services.survey_definition_service import content_hash, copy_content_set, serialize_template
from app.services.survey_validation import validate_content_set
from app.services.template_service import assert_revision, editable_content_set, get_template, version_content_set
from app.services.audit_service import AuditActor, record_event


def _parse_label(value: str) -> tuple[str, int, int]:
    label = value.strip()
    match = SEMANTIC_VERSION_PATTERN.fullmatch(label)
    if match is None:
        raise SurveyError("version_label_invalid", "Use a MAJOR.MINOR version such as 1.0 or 2.3.", 422)
    major, minor = int(match.group(1)), int(match.group(2))
    return f"{major}.{minor}", major, minor


def _validation_error(result) -> SurveyError:
    return SurveyError(
        "survey_validation_failed",
        "Correct the questionnaire validation errors before creating or locking a version.",
        422,
        result.errors,
    )


def create_version(db: Session, template_id: int, *, version_label: str, expected_revision: int, admin_id: int, actor: AuditActor | None = None) -> SurveyVersion:
    template = get_template(db, template_id, for_update=True)
    assert_revision(template, expected_revision)
    if template.status == "retired":
        raise SurveyError("template_retired", "Retired templates cannot create versions.", 409)
    source_set = editable_content_set(db, template.id)
    validation = validate_content_set(db, source_set.id)
    if not validation.valid:
        raise _validation_error(validation)
    label, major, minor = _parse_label(version_label)
    version = SurveyVersion(
        template_id=template.id, version_label=label, version_major=major, version_minor=minor,
        snapshot_name=template.name, snapshot_description=template.description,
        status=VersionStatus.DRAFT.value, source_template_revision=template.revision,
        content_hash="0" * 64, created_by_admin_id=admin_id,
    )
    try:
        db.add(version)
        db.flush()
        target_set = SurveyContentSet(survey_version_id=version.id)
        db.add(target_set)
        db.flush()
        copy_content_set(db, source_set.id, target_set.id)
        version.content_hash = content_hash(db, target_set.id)
        if actor is not None:
            record_event(
                db, actor=actor, action="version_created", entity_type="survey_version",
                entity_id=version.id, entity_label=f"{template.name} {version.version_label}",
                details={"version_label": version.version_label, "source_version_id": None},
            )
        db.commit()
        db.refresh(version)
        return version
    except IntegrityError:
        db.rollback()
        raise SurveyError("version_label_conflict", "That version label already exists for this template.", 409) from None
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("version_create_failed", "The survey version could not be created.", 500) from None


def get_version(db: Session, version_id: int, *, for_update: bool = False) -> SurveyVersion:
    statement = select(SurveyVersion).where(SurveyVersion.id == version_id)
    if for_update:
        statement = statement.with_for_update()
    version = db.scalar(statement)
    if version is None:
        raise SurveyError("version_not_found", "Survey version not found.", 404)
    return version


def list_versions(
    db: Session,
    *,
    template_id: int | None = None,
    status: str | None = None,
    selectable_only: bool = False,
) -> list[SurveyVersion]:
    statement = select(SurveyVersion).order_by(SurveyVersion.created_at.desc(), SurveyVersion.id.desc())
    if template_id is not None:
        statement = statement.where(SurveyVersion.template_id == template_id)
    if status is not None:
        statement = statement.where(SurveyVersion.status == status)
    if selectable_only:
        statement = statement.join(
            SurveyTemplate,
            SurveyTemplate.current_locked_version_id == SurveyVersion.id,
        ).where(SurveyVersion.status == VersionStatus.LOCKED.value)
    return list(db.scalars(statement).all())


def read_version(db: Session, version_id: int):
    version = get_version(db, version_id)
    template = get_template(db, version.template_id)
    content_set = version_content_set(db, version.id)
    definition = serialize_template(
        db, template, content_set.id, name=version.snapshot_name,
        description=version.snapshot_description, revision=version.source_template_revision,
    )
    return version, definition


def approve_and_lock(db: Session, version_id: int, *, admin_id: int, actor: AuditActor | None = None) -> SurveyVersion:
    version = get_version(db, version_id, for_update=True)
    if version.status != VersionStatus.DRAFT.value:
        raise SurveyError("version_not_draft", "Only draft versions can be approved and locked.", 409)
    template = get_template(db, version.template_id, for_update=True)
    content_set = version_content_set(db, version.id)
    validation = validate_content_set(db, content_set.id)
    if not validation.valid:
        raise _validation_error(validation)
    if content_hash(db, content_set.id) != version.content_hash:
        raise SurveyError("version_snapshot_changed", "The version snapshot changed after creation and cannot be locked.", 409)
    now = datetime.now(UTC)
    current_versions = list(
        db.scalars(
            select(SurveyVersion).where(
                SurveyVersion.template_id == template.id,
                SurveyVersion.status == VersionStatus.LOCKED.value,
                SurveyVersion.id != version.id,
            ).with_for_update()
        ).all()
    )
    for current in current_versions:
        current.status = VersionStatus.SUPERSEDED.value
        if actor is not None:
            record_event(
                db, actor=actor, action="version_superseded", entity_type="survey_version",
                entity_id=current.id, entity_label=f"{template.name} {current.version_label}",
                details={"replacement_version_id": version.id},
            )
    version.status = VersionStatus.LOCKED.value
    version.locked_by_admin_id = admin_id
    version.locked_at = now
    template.current_locked_version_id = version.id
    if actor is not None:
        record_event(
            db, actor=actor, action="version_locked", entity_type="survey_version",
            entity_id=version.id, entity_label=f"{template.name} {version.version_label}",
            details={"version_label": version.version_label},
        )
    db.commit()
    db.refresh(version)
    return version


def delete_version(db: Session, version_id: int, *, actor: AuditActor | None = None) -> None:
    version = get_version(db, version_id, for_update=True)
    if version.status != VersionStatus.DRAFT.value:
        raise SurveyError("version_immutable", "Locked and superseded versions cannot be deleted.", 409)
    template = get_template(db, version.template_id)
    version_label = version.version_label
    db.delete(version)
    if actor is not None:
        record_event(
            db, actor=actor, action="version_deleted", entity_type="survey_version",
            entity_id=version_id, entity_label=f"{template.name} {version_label}",
            details={"version_label": version_label},
        )
    db.commit()
