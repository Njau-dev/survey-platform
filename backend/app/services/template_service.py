from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.models.survey_content_set import SurveyContentSet
from app.models.survey_template import SurveyTemplate
from app.models.survey_version import SurveyVersion
from app.services.survey_definition_service import copy_content_set, serialize_template
from app.services.audit_service import AuditActor, record_event


def get_template(db: Session, template_id: int, *, for_update: bool = False) -> SurveyTemplate:
    statement = select(SurveyTemplate).where(SurveyTemplate.id == template_id)
    if for_update:
        statement = statement.with_for_update()
    template = db.scalar(statement)
    if template is None:
        raise SurveyError("template_not_found", "Survey template not found.", 404)
    return template


def editable_content_set(db: Session, template_id: int) -> SurveyContentSet:
    content_set = db.scalar(
        select(SurveyContentSet).where(SurveyContentSet.editable_template_id == template_id)
    )
    if content_set is None:
        raise SurveyError("template_definition_missing", "The editable questionnaire definition is missing.", 500)
    return content_set


def version_content_set(db: Session, version_id: int) -> SurveyContentSet:
    content_set = db.scalar(
        select(SurveyContentSet).where(SurveyContentSet.survey_version_id == version_id)
    )
    if content_set is None:
        raise SurveyError("version_definition_missing", "The version questionnaire definition is missing.", 500)
    return content_set


def assert_revision(template: SurveyTemplate, expected_revision: int) -> None:
    if template.revision != expected_revision:
        raise SurveyError(
            "stale_template_revision",
            "This template changed in another session. Reload it before continuing.",
            409,
        )


def assert_editable(template: SurveyTemplate) -> None:
    if template.status == "retired":
        raise SurveyError("template_retired", "Reactivate this template before editing it.", 409)


def touch(template: SurveyTemplate) -> None:
    template.revision += 1


def list_templates(db: Session, *, search: str | None = None, status: str | None = None) -> list[SurveyTemplate]:
    statement = select(SurveyTemplate).order_by(SurveyTemplate.updated_at.desc(), SurveyTemplate.id.desc())
    if search:
        statement = statement.where(func.lower(SurveyTemplate.name).contains(search.strip().lower()))
    if status:
        statement = statement.where(SurveyTemplate.status == status)
    return list(db.scalars(statement).all())


def create_template(db: Session, *, name: str, description: str | None, admin_id: int, actor: AuditActor | None = None) -> SurveyTemplate:
    template = SurveyTemplate(
        name=name.strip(), description=description.strip() if description else None,
        status="draft", revision=1, created_by_admin_id=admin_id,
    )
    try:
        db.add(template)
        db.flush()
        db.add(SurveyContentSet(editable_template_id=template.id))
        if actor is not None:
            record_event(db, actor=actor, action="template_created", entity_type="survey_template", entity_id=template.id, entity_label=template.name)
        db.commit()
        db.refresh(template)
        return template
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("template_create_failed", "The survey template could not be created.", 500) from None


def update_template(db: Session, template_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    template = get_template(db, template_id, for_update=True)
    assert_revision(template, payload.expected_revision)
    if template.status == "retired" and payload.status not in {None, "active"}:
        raise SurveyError("template_retired", "Reactivate this template before editing it.", 409)
    fields = payload.model_fields_set
    if "name" in fields and payload.name is not None:
        template.name = payload.name.strip()
    if "description" in fields:
        template.description = payload.description.strip() if payload.description else None
    if "status" in fields and payload.status is not None:
        template.status = payload.status.value
    touch(template)
    if actor is not None:
        record_event(
            db, actor=actor, action="template_updated", entity_type="survey_template",
            entity_id=template.id, entity_label=template.name,
            details={"changed_fields": sorted(fields)},
        )
    db.commit()
    db.refresh(template)
    return template


def delete_template(db: Session, template_id: int, *, expected_revision: int, actor: AuditActor | None = None) -> None:
    template = get_template(db, template_id, for_update=True)
    assert_revision(template, expected_revision)
    if db.scalar(select(SurveyVersion.id).where(SurveyVersion.template_id == template_id).limit(1)):
        raise SurveyError("template_has_versions", "Templates with versions must be retired instead of deleted.", 409)
    template_name = template.name
    db.delete(template)
    if actor is not None:
        record_event(db, actor=actor, action="template_deleted", entity_type="survey_template", entity_id=template_id, entity_label=template_name)
    db.commit()


def duplicate_template(db: Session, template_id: int, *, name: str, expected_revision: int, admin_id: int, actor: AuditActor | None = None) -> SurveyTemplate:
    source_template = get_template(db, template_id, for_update=True)
    assert_revision(source_template, expected_revision)
    source_set = editable_content_set(db, template_id)
    copied = SurveyTemplate(
        name=name.strip(), description=source_template.description, status="draft",
        revision=1, created_by_admin_id=admin_id,
    )
    try:
        db.add(copied)
        db.flush()
        target_set = SurveyContentSet(editable_template_id=copied.id)
        db.add(target_set)
        db.flush()
        copy_content_set(db, source_set.id, target_set.id)
        if actor is not None:
            record_event(
                db, actor=actor, action="template_duplicated", entity_type="survey_template",
                entity_id=copied.id, entity_label=copied.name,
                details={"source_template_id": source_template.id},
            )
        db.commit()
        db.refresh(copied)
        return copied
    except (IntegrityError, SQLAlchemyError):
        db.rollback()
        raise SurveyError("template_duplicate_failed", "The survey template could not be duplicated.", 500) from None


def read_template(db: Session, template_id: int):
    template = get_template(db, template_id)
    content_set = editable_content_set(db, template_id)
    return serialize_template(db, template, content_set.id)
