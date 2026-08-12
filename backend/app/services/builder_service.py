from collections.abc import Sequence

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.survey import (
    MAX_MATRIX_ROWS,
    MAX_OPTIONS_PER_QUESTION,
    MAX_QUESTIONS_PER_SECTION,
    MAX_SECTIONS,
    QUESTION_CODE_PATTERN,
    SCALE_OPTIONS,
    QuestionType,
    ScaleKind,
)
from app.models.matrix_row import MatrixRow
from app.models.question_option import QuestionOption
from app.models.question_role_visibility import QuestionRoleVisibility
from app.models.question_rule import QuestionRule
from app.models.section_role_visibility import SectionRoleVisibility
from app.models.survey_content_set import SurveyContentSet
from app.models.survey_question import SurveyQuestion
from app.models.survey_section import SurveySection
from app.models.survey_template import SurveyTemplate
from app.services.audit_service import AuditActor, record_event
from app.services.template_service import assert_editable, assert_revision, get_template, touch


PREDEFINED_TYPES = {
    QuestionType.AGREEMENT_SCALE.value: ScaleKind.AGREEMENT.value,
    QuestionType.SATISFACTION_SCALE.value: ScaleKind.SATISFACTION.value,
    QuestionType.EASE_SCALE.value: ScaleKind.EASE.value,
    QuestionType.FREQUENCY_SCALE.value: ScaleKind.FREQUENCY.value,
    QuestionType.LIKELIHOOD_SCALE.value: ScaleKind.LIKELIHOOD.value,
}
OPTION_TYPES = {
    QuestionType.SINGLE_CHOICE.value,
    QuestionType.MULTIPLE_CHOICE.value,
    QuestionType.RATING_SCALE.value,
    *PREDEFINED_TYPES.keys(),
    QuestionType.MATRIX.value,
}
COMMENT_TYPES = OPTION_TYPES


def normalize_code(value: str | None, *, required: bool = True) -> str | None:
    if value is None or not value.strip():
        if required:
            raise SurveyError("question_code_required", "Answerable questions require a stable code.", 422)
        return None
    code = value.strip().upper()
    if not QUESTION_CODE_PATTERN.fullmatch(code):
        raise SurveyError("question_code_invalid", "Use uppercase letters, numbers and single underscores for codes.", 422)
    return code


def _editable_context(db: Session, content_set_id: int, expected_revision: int) -> SurveyTemplate:
    content_set = db.get(SurveyContentSet, content_set_id)
    if content_set is None or content_set.editable_template_id is None:
        raise SurveyError("version_immutable", "Version snapshot content cannot be edited.", 409)
    template = get_template(db, content_set.editable_template_id, for_update=True)
    assert_revision(template, expected_revision)
    assert_editable(template)
    return template


def _section(db: Session, section_id: int) -> SurveySection:
    section = db.get(SurveySection, section_id)
    if section is None:
        raise SurveyError("section_not_found", "Survey section not found.", 404)
    return section


def _question(db: Session, question_id: int) -> SurveyQuestion:
    question = db.get(SurveyQuestion, question_id)
    if question is None:
        raise SurveyError("question_not_found", "Survey question not found.", 404)
    return question


def _option(db: Session, option_id: int) -> QuestionOption:
    option = db.get(QuestionOption, option_id)
    if option is None:
        raise SurveyError("option_not_found", "Question option not found.", 404)
    return option


def _row(db: Session, row_id: int) -> MatrixRow:
    row = db.get(MatrixRow, row_id)
    if row is None:
        raise SurveyError("matrix_row_not_found", "Matrix row not found.", 404)
    return row


def _replace_section_roles(db: Session, section: SurveySection, roles: Sequence[object]) -> None:
    db.execute(delete(SectionRoleVisibility).where(SectionRoleVisibility.section_id == section.id))
    for role in roles:
        db.add(SectionRoleVisibility(section_id=section.id, role=getattr(role, "value", role)))


def _section_role_values(db: Session, section_id: int) -> set[str]:
    return set(db.scalars(select(SectionRoleVisibility.role).where(SectionRoleVisibility.section_id == section_id)).all())


def _replace_question_roles(db: Session, question: SurveyQuestion, roles: Sequence[object]) -> None:
    values = {str(getattr(role, "value", role)) for role in roles}
    section_roles = _section_role_values(db, question.section_id)
    if section_roles and not values.issubset(section_roles):
        raise SurveyError("question_roles_expand_section", "Question roles may only narrow the parent section roles.", 422)
    db.execute(delete(QuestionRoleVisibility).where(QuestionRoleVisibility.question_id == question.id))
    for role in sorted(values):
        db.add(QuestionRoleVisibility(question_id=question.id, role=role))


def _validate_filter_source(db: Session, question: SurveyQuestion) -> None:
    source_id = question.option_filter_source_question_id
    if source_id is None:
        return
    if question.question_type != QuestionType.SINGLE_CHOICE.value:
        raise SurveyError("option_filter_target_invalid", "Dependent options are supported only on single-choice questions.", 422)
    source = _question(db, source_id)
    if source.content_set_id != question.content_set_id or source.question_type != QuestionType.MULTIPLE_CHOICE.value:
        raise SurveyError("option_filter_source_invalid", "Dependent options must use a multiple-choice source in the same template.", 422)
    if source.id == question.id:
        raise SurveyError("option_filter_self_reference", "A question cannot filter its own options.", 422)


def _validate_question_fields(question: SurveyQuestion) -> None:
    kind = question.question_type
    if kind == QuestionType.INFORMATION_BLOCK.value:
        if question.is_required or question.comments_enabled or question.code:
            raise SurveyError("information_block_configuration_invalid", "Information blocks cannot be required, coded, or commented.", 422)
    else:
        question.code = normalize_code(question.code)
    if question.comments_enabled and kind not in COMMENT_TYPES:
        raise SurveyError("comments_not_supported", "Comments are not supported for this question type.", 422)
    if question.comments_enabled and not question.comments_prompt:
        question.comments_prompt = "Tell us more about your experience."
    if not question.comments_enabled:
        question.comments_prompt = None
    if kind != QuestionType.MULTIPLE_CHOICE.value and (question.min_choices is not None or question.max_choices is not None):
        raise SurveyError("choice_limits_not_supported", "Selection limits apply only to multiple-choice questions.", 422)
    if question.min_choices is not None and question.max_choices is not None and question.min_choices > question.max_choices:
        raise SurveyError("choice_limits_invalid", "Minimum choices cannot exceed maximum choices.", 422)
    if kind not in {QuestionType.SHORT_TEXT.value, QuestionType.LONG_TEXT.value} and question.max_length is not None:
        raise SurveyError("max_length_not_supported", "Maximum length applies only to text questions.", 422)
    if kind == QuestionType.SHORT_TEXT.value and (question.max_length is None or question.max_length > 500):
        raise SurveyError("short_text_length_invalid", "Short text requires a maximum length between 1 and 500.", 422)
    if kind == QuestionType.LONG_TEXT.value and question.max_length is None:
        question.max_length = 2000
    if kind == QuestionType.MATRIX.value and question.scale_kind is None:
        raise SurveyError("matrix_scale_required", "Matrix questions require a shared scale.", 422)
    if kind != QuestionType.MATRIX.value and kind not in PREDEFINED_TYPES and question.scale_kind is not None:
        raise SurveyError("scale_kind_not_supported", "This question type does not use a scale kind.", 422)
    if kind in PREDEFINED_TYPES:
        question.scale_kind = PREDEFINED_TYPES[kind]


def _add_predefined_options(db: Session, question: SurveyQuestion) -> None:
    scale = question.scale_kind
    if scale in SCALE_OPTIONS:
        for position, label in enumerate(SCALE_OPTIONS[scale], start=1):
            db.add(QuestionOption(
                content_set_id=question.content_set_id, question_id=question.id,
                label=label, score=position, is_exclusion_option=False, position=position,
            ))


def _commit(
    db: Session,
    code: str,
    message: str,
    *,
    actor: AuditActor | None = None,
    template: SurveyTemplate | None = None,
    operation: str | None = None,
) -> None:
    try:
        if actor is not None and template is not None and operation is not None:
            record_event(
                db,
                actor=actor,
                action="template_builder_updated",
                entity_type="survey_template",
                entity_id=template.id,
                entity_label=template.name,
                details={"operation": operation},
            )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise SurveyError(code, message, 409) from None
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError(code, message, 500) from None


def create_section(db: Session, template_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    template = get_template(db, template_id, for_update=True)
    assert_revision(template, payload.expected_revision)
    assert_editable(template)
    content_set = db.scalar(select(SurveyContentSet).where(SurveyContentSet.editable_template_id == template_id))
    count = db.scalar(select(func.count()).select_from(SurveySection).where(SurveySection.content_set_id == content_set.id)) or 0
    if count >= MAX_SECTIONS:
        raise SurveyError("section_limit_reached", f"A template may contain at most {MAX_SECTIONS} sections.", 422)
    section = SurveySection(content_set_id=content_set.id, title=payload.title.strip(), description=payload.description.strip() if payload.description else None, position=count + 1)
    db.add(section)
    db.flush()
    _replace_section_roles(db, section, payload.roles)
    touch(template)
    _commit(db, "section_create_failed", "The section could not be created.", actor=actor, template=template, operation="section_created")
    return template


def update_section(db: Session, section_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    section = _section(db, section_id)
    template = _editable_context(db, section.content_set_id, payload.expected_revision)
    fields = payload.model_fields_set
    if "title" in fields and payload.title is not None:
        section.title = payload.title.strip()
    if "description" in fields:
        section.description = payload.description.strip() if payload.description else None
    if "roles" in fields and payload.roles is not None:
        new_roles = {role.value for role in payload.roles}
        question_ids = list(db.scalars(select(SurveyQuestion.id).where(SurveyQuestion.section_id == section.id)).all())
        if new_roles:
            for question_id in question_ids:
                q_roles = set(db.scalars(select(QuestionRoleVisibility.role).where(QuestionRoleVisibility.question_id == question_id)).all())
                if q_roles and not q_roles.issubset(new_roles):
                    raise SurveyError("section_roles_exclude_question", "Update question roles before narrowing this section.", 422)
        _replace_section_roles(db, section, payload.roles)
    touch(template)
    _commit(db, "section_update_failed", "The section could not be updated.", actor=actor, template=template, operation="section_updated")
    return template


def create_question(db: Session, section_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    section = _section(db, section_id)
    template = _editable_context(db, section.content_set_id, payload.expected_revision)
    count = db.scalar(select(func.count()).select_from(SurveyQuestion).where(SurveyQuestion.section_id == section.id)) or 0
    if count >= MAX_QUESTIONS_PER_SECTION:
        raise SurveyError("question_limit_reached", f"A section may contain at most {MAX_QUESTIONS_PER_SECTION} questions.", 422)
    question = SurveyQuestion(
        content_set_id=section.content_set_id, section_id=section.id,
        code=normalize_code(payload.code, required=payload.question_type != QuestionType.INFORMATION_BLOCK),
        question_type=payload.question_type.value, prompt=payload.prompt.strip(),
        is_required=payload.is_required, comments_enabled=payload.comments_enabled,
        comments_prompt=payload.comments_prompt.strip() if payload.comments_prompt else None,
        min_choices=payload.min_choices, max_choices=payload.max_choices, max_length=payload.max_length,
        scale_kind=payload.scale_kind.value if payload.scale_kind else None,
        option_filter_source_question_id=payload.option_filter_source_question_id, position=count + 1,
    )
    db.add(question)
    db.flush()
    _validate_question_fields(question)
    _validate_filter_source(db, question)
    _replace_question_roles(db, question, payload.roles)
    _add_predefined_options(db, question)
    touch(template)
    _commit(db, "question_create_failed", "The question could not be created. Check that its code is unique.", actor=actor, template=template, operation="question_created")
    return template


def update_question(db: Session, question_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    question = _question(db, question_id)
    template = _editable_context(db, question.content_set_id, payload.expected_revision)
    fields = payload.model_fields_set
    if "question_type" in fields and payload.question_type is not None and payload.question_type.value != question.question_type:
        child_count = (db.scalar(select(func.count()).select_from(QuestionOption).where(QuestionOption.question_id == question.id)) or 0) + (db.scalar(select(func.count()).select_from(MatrixRow).where(MatrixRow.question_id == question.id)) or 0)
        if child_count:
            raise SurveyError("question_type_change_requires_empty_question", "Delete existing options and matrix rows before changing the question type.", 409)
        question.question_type = payload.question_type.value
    scalar_fields = ("prompt", "is_required", "comments_enabled", "comments_prompt", "min_choices", "max_choices", "max_length", "option_filter_source_question_id")
    for field in scalar_fields:
        if field in fields:
            value = getattr(payload, field)
            if isinstance(value, str):
                value = value.strip()
            setattr(question, field, value)
    if "code" in fields:
        question.code = normalize_code(payload.code, required=question.question_type != QuestionType.INFORMATION_BLOCK.value)
    if "scale_kind" in fields:
        question.scale_kind = payload.scale_kind.value if payload.scale_kind else None
    _validate_question_fields(question)
    _validate_filter_source(db, question)
    if "roles" in fields and payload.roles is not None:
        _replace_question_roles(db, question, payload.roles)
    if question.question_type in PREDEFINED_TYPES and not db.scalar(select(QuestionOption.id).where(QuestionOption.question_id == question.id).limit(1)):
        _add_predefined_options(db, question)
    touch(template)
    _commit(db, "question_update_failed", "The question could not be updated. Check that its code is unique.", actor=actor, template=template, operation="question_updated")
    return template


def create_option(db: Session, question_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    question = _question(db, question_id)
    template = _editable_context(db, question.content_set_id, payload.expected_revision)
    if question.question_type not in OPTION_TYPES:
        raise SurveyError("options_not_supported", "This question type cannot have answer options.", 422)
    count = db.scalar(select(func.count()).select_from(QuestionOption).where(QuestionOption.question_id == question.id)) or 0
    if count >= MAX_OPTIONS_PER_QUESTION:
        raise SurveyError("option_limit_reached", f"A question may contain at most {MAX_OPTIONS_PER_QUESTION} options.", 422)
    if question.question_type in PREDEFINED_TYPES and not payload.is_exclusion_option:
        raise SurveyError("predefined_scale_locked", "Predefined scale options cannot be changed.", 409)
    if payload.is_exclusion_option and db.scalar(select(QuestionOption.id).where(QuestionOption.question_id == question.id, QuestionOption.is_exclusion_option.is_(True)).limit(1)):
        raise SurveyError("exclusion_option_exists", "A question may have only one exclusion option.", 422)
    if payload.is_exclusion_option and payload.score is not None:
        raise SurveyError("exclusion_option_scored", "Exclusion options cannot have a score.", 422)
    option = QuestionOption(
        content_set_id=question.content_set_id, question_id=question.id, label=payload.label.strip(),
        score=payload.score, is_exclusion_option=payload.is_exclusion_option,
        source_option_id=payload.source_option_id, position=count + 1,
    )
    db.add(option)
    db.flush()
    _validate_option_source(db, question, option)
    touch(template)
    _commit(db, "option_create_failed", "The answer option could not be created.", actor=actor, template=template, operation="option_created")
    return template


def _validate_option_source(db: Session, question: SurveyQuestion, option: QuestionOption) -> None:
    if question.option_filter_source_question_id is None:
        if option.source_option_id is not None:
            raise SurveyError("source_option_not_supported", "This question is not configured for dependent options.", 422)
        return
    if option.source_option_id is None:
        raise SurveyError("source_option_required", "Each dependent option must map to a source option.", 422)
    source = _option(db, option.source_option_id)
    if source.question_id != question.option_filter_source_question_id:
        raise SurveyError("source_option_invalid", "The mapped option must belong to the configured source question.", 422)


def update_option(db: Session, option_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    option = _option(db, option_id)
    question = _question(db, option.question_id)
    template = _editable_context(db, option.content_set_id, payload.expected_revision)
    if question.question_type in PREDEFINED_TYPES and not option.is_exclusion_option:
        raise SurveyError("predefined_scale_locked", "Predefined scale options cannot be changed.", 409)
    fields = payload.model_fields_set
    for field in ("label", "score", "is_exclusion_option", "source_option_id"):
        if field in fields:
            value = getattr(payload, field)
            if field == "label" and value is not None:
                value = value.strip()
            setattr(option, field, value)
    if option.is_exclusion_option:
        option.score = None
        duplicate = db.scalar(select(QuestionOption.id).where(QuestionOption.question_id == question.id, QuestionOption.is_exclusion_option.is_(True), QuestionOption.id != option.id).limit(1))
        if duplicate:
            raise SurveyError("exclusion_option_exists", "A question may have only one exclusion option.", 422)
    _validate_option_source(db, question, option)
    touch(template)
    _commit(db, "option_update_failed", "The answer option could not be updated.", actor=actor, template=template, operation="option_updated")
    return template


def create_matrix_row(db: Session, question_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    question = _question(db, question_id)
    template = _editable_context(db, question.content_set_id, payload.expected_revision)
    if question.question_type != QuestionType.MATRIX.value:
        raise SurveyError("matrix_rows_not_supported", "Only matrix questions can contain rows.", 422)
    count = db.scalar(select(func.count()).select_from(MatrixRow).where(MatrixRow.question_id == question.id)) or 0
    if count >= MAX_MATRIX_ROWS:
        raise SurveyError("matrix_row_limit_reached", f"A matrix may contain at most {MAX_MATRIX_ROWS} rows.", 422)
    row = MatrixRow(content_set_id=question.content_set_id, question_id=question.id, code=normalize_code(payload.code), label=payload.label.strip(), position=count + 1)
    db.add(row)
    touch(template)
    _commit(db, "matrix_row_create_failed", "The matrix row could not be created. Check that its code is unique.", actor=actor, template=template, operation="matrix_row_created")
    return template


def update_matrix_row(db: Session, row_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    row = _row(db, row_id)
    template = _editable_context(db, row.content_set_id, payload.expected_revision)
    fields = payload.model_fields_set
    if "code" in fields:
        row.code = normalize_code(payload.code)
    if "label" in fields and payload.label is not None:
        row.label = payload.label.strip()
    touch(template)
    _commit(db, "matrix_row_update_failed", "The matrix row could not be updated. Check that its code is unique.", actor=actor, template=template, operation="matrix_row_updated")
    return template


def _reorder(db: Session, records: list[object], record_id: int, direction: str) -> None:
    index = next((i for i, item in enumerate(records) if item.id == record_id), None)
    if index is None:
        raise SurveyError("order_item_not_found", "The item could not be reordered.", 404)
    target = index - 1 if direction == "up" else index + 1
    if target < 0 or target >= len(records):
        return
    records[index], records[target] = records[target], records[index]
    for item in records:
        item.position = -item.id
    db.flush()
    for position, item in enumerate(records, start=1):
        item.position = position
    db.flush()


def move_section(db: Session, section_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    section = _section(db, section_id)
    template = _editable_context(db, section.content_set_id, payload.expected_revision)
    records = list(db.scalars(select(SurveySection).where(SurveySection.content_set_id == section.content_set_id).order_by(SurveySection.position)).all())
    _reorder(db, records, section.id, payload.direction)
    touch(template)
    _commit(db, "section_move_failed", "The section could not be moved.", actor=actor, template=template, operation="section_reordered")
    return template


def move_question(db: Session, question_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    question = _question(db, question_id)
    template = _editable_context(db, question.content_set_id, payload.expected_revision)
    records = list(db.scalars(select(SurveyQuestion).where(SurveyQuestion.section_id == question.section_id).order_by(SurveyQuestion.position)).all())
    _reorder(db, records, question.id, payload.direction)
    touch(template)
    _commit(db, "question_move_failed", "The question could not be moved.", actor=actor, template=template, operation="question_reordered")
    return template


def move_option(db: Session, option_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    option = _option(db, option_id)
    question = _question(db, option.question_id)
    template = _editable_context(db, option.content_set_id, payload.expected_revision)
    if question.question_type in PREDEFINED_TYPES:
        raise SurveyError("predefined_scale_locked", "Predefined scale options cannot be reordered.", 409)
    records = list(db.scalars(select(QuestionOption).where(QuestionOption.question_id == option.question_id).order_by(QuestionOption.position)).all())
    _reorder(db, records, option.id, payload.direction)
    touch(template)
    _commit(db, "option_move_failed", "The option could not be moved.", actor=actor, template=template, operation="option_reordered")
    return template


def move_matrix_row(db: Session, row_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    row = _row(db, row_id)
    template = _editable_context(db, row.content_set_id, payload.expected_revision)
    records = list(db.scalars(select(MatrixRow).where(MatrixRow.question_id == row.question_id).order_by(MatrixRow.position)).all())
    _reorder(db, records, row.id, payload.direction)
    touch(template)
    _commit(db, "matrix_row_move_failed", "The matrix row could not be moved.", actor=actor, template=template, operation="matrix_row_reordered")
    return template


def _renumber(db: Session, records: list[object]) -> None:
    for item in records:
        item.position = -item.id
    db.flush()
    for position, item in enumerate(records, start=1):
        item.position = position


def delete_section(db: Session, section_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    section = _section(db, section_id)
    template = _editable_context(db, section.content_set_id, payload.expected_revision)
    question_ids = list(db.scalars(select(SurveyQuestion.id).where(SurveyQuestion.section_id == section.id)).all())
    dependencies = list(db.scalars(select(QuestionRule).where(or_(QuestionRule.target_section_id == section.id, QuestionRule.source_question_id.in_(question_ids), QuestionRule.target_question_id.in_(question_ids)))).all()) if question_ids else list(db.scalars(select(QuestionRule).where(QuestionRule.target_section_id == section.id)).all())
    if dependencies and not payload.delete_dependent_rules:
        raise SurveyError("rule_dependencies_exist", "Delete the dependent conditional rules first or confirm their removal.", 409)
    for rule in dependencies:
        db.delete(rule)
    if question_ids:
        db.execute(update(SurveyQuestion).where(SurveyQuestion.option_filter_source_question_id.in_(question_ids)).values(option_filter_source_question_id=None))
    db.delete(section)
    db.flush()
    remaining = list(db.scalars(select(SurveySection).where(SurveySection.content_set_id == section.content_set_id).order_by(SurveySection.position)).all())
    _renumber(db, remaining)
    touch(template)
    _commit(db, "section_delete_failed", "The section could not be deleted.", actor=actor, template=template, operation="section_deleted")
    return template


def delete_question(db: Session, question_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    question = _question(db, question_id)
    template = _editable_context(db, question.content_set_id, payload.expected_revision)
    dependencies = list(db.scalars(select(QuestionRule).where(or_(QuestionRule.source_question_id == question.id, QuestionRule.target_question_id == question.id))).all())
    filtered_targets = list(db.scalars(select(SurveyQuestion).where(SurveyQuestion.option_filter_source_question_id == question.id)).all())
    if (dependencies or filtered_targets) and not payload.delete_dependent_rules:
        raise SurveyError("question_dependencies_exist", "This question is used by rules or dependent options. Confirm dependency removal.", 409)
    for rule in dependencies:
        db.delete(rule)
    for target in filtered_targets:
        target.option_filter_source_question_id = None
        db.execute(update(QuestionOption).where(QuestionOption.question_id == target.id).values(source_option_id=None))
    section_id = question.section_id
    db.delete(question)
    db.flush()
    remaining = list(db.scalars(select(SurveyQuestion).where(SurveyQuestion.section_id == section_id).order_by(SurveyQuestion.position)).all())
    _renumber(db, remaining)
    touch(template)
    _commit(db, "question_delete_failed", "The question could not be deleted.", actor=actor, template=template, operation="question_deleted")
    return template


def delete_option(db: Session, option_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    option = _option(db, option_id)
    question = _question(db, option.question_id)
    template = _editable_context(db, option.content_set_id, payload.expected_revision)
    if question.question_type in PREDEFINED_TYPES and not option.is_exclusion_option:
        raise SurveyError("predefined_scale_locked", "Predefined scale options cannot be deleted.", 409)
    dependencies = list(db.scalars(select(QuestionRule).where(QuestionRule.comparison_option_id == option.id)).all())
    mapped = list(db.scalars(select(QuestionOption).where(QuestionOption.source_option_id == option.id)).all())
    if (dependencies or mapped) and not payload.delete_dependent_rules:
        raise SurveyError("option_dependencies_exist", "This option is used by a rule or dependent option. Confirm dependency removal.", 409)
    for rule in dependencies:
        db.delete(rule)
    for target in mapped:
        target.source_option_id = None
    question_id = option.question_id
    db.delete(option)
    db.flush()
    remaining = list(db.scalars(select(QuestionOption).where(QuestionOption.question_id == question_id).order_by(QuestionOption.position)).all())
    _renumber(db, remaining)
    touch(template)
    _commit(db, "option_delete_failed", "The option could not be deleted.", actor=actor, template=template, operation="option_deleted")
    return template


def delete_matrix_row(db: Session, row_id: int, payload, *, actor: AuditActor | None = None) -> SurveyTemplate:
    row = _row(db, row_id)
    template = _editable_context(db, row.content_set_id, payload.expected_revision)
    question_id = row.question_id
    db.delete(row)
    db.flush()
    remaining = list(db.scalars(select(MatrixRow).where(MatrixRow.question_id == question_id).order_by(MatrixRow.position)).all())
    _renumber(db, remaining)
    touch(template)
    _commit(db, "matrix_row_delete_failed", "The matrix row could not be deleted.", actor=actor, template=template, operation="matrix_row_deleted")
    return template


def duplicate_question(db: Session, question_id: int, *, expected_revision: int, actor: AuditActor | None = None) -> SurveyTemplate:
    source = _question(db, question_id)
    template = _editable_context(db, source.content_set_id, expected_revision)
    count = db.scalar(select(func.count()).select_from(SurveyQuestion).where(SurveyQuestion.section_id == source.section_id)) or 0
    code = f"{source.code}_COPY" if source.code else None
    if code and len(code) > 64:
        code = None
    copied = SurveyQuestion(
        content_set_id=source.content_set_id, section_id=source.section_id, code=code,
        question_type=source.question_type, prompt=f"{source.prompt} (copy)", is_required=source.is_required,
        comments_enabled=source.comments_enabled, comments_prompt=source.comments_prompt,
        min_choices=source.min_choices, max_choices=source.max_choices, max_length=source.max_length,
        scale_kind=source.scale_kind, option_filter_source_question_id=source.option_filter_source_question_id,
        position=count + 1,
    )
    db.add(copied)
    db.flush()
    option_map: dict[int, int] = {}
    for option in db.scalars(select(QuestionOption).where(QuestionOption.question_id == source.id).order_by(QuestionOption.position)).all():
        new_option = QuestionOption(content_set_id=source.content_set_id, question_id=copied.id, label=option.label, score=option.score, is_exclusion_option=option.is_exclusion_option, position=option.position)
        db.add(new_option)
        db.flush()
        option_map[option.id] = new_option.id
    for option in db.scalars(select(QuestionOption).where(QuestionOption.question_id == source.id)).all():
        if option.source_option_id:
            db.get(QuestionOption, option_map[option.id]).source_option_id = option.source_option_id
    for row in db.scalars(select(MatrixRow).where(MatrixRow.question_id == source.id).order_by(MatrixRow.position)).all():
        candidate = f"{row.code}_COPY"
        db.add(MatrixRow(content_set_id=source.content_set_id, question_id=copied.id, code=candidate[:64], label=row.label, position=row.position))
    roles = list(db.scalars(select(QuestionRoleVisibility.role).where(QuestionRoleVisibility.question_id == source.id)).all())
    _replace_question_roles(db, copied, roles)
    touch(template)
    _commit(db, "question_duplicate_failed", "The question could not be duplicated. Update the copied analytical codes.", actor=actor, template=template, operation="question_duplicated")
    return template
