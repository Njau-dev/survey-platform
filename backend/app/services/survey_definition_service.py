import hashlib
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.matrix_row import MatrixRow
from app.models.question_option import QuestionOption
from app.models.question_role_visibility import QuestionRoleVisibility
from app.models.question_rule import QuestionRule
from app.models.section_role_visibility import SectionRoleVisibility
from app.models.survey_question import SurveyQuestion
from app.models.survey_section import SurveySection
from app.models.survey_template import SurveyTemplate
from app.schemas.question_option import MatrixRowRead, QuestionOptionRead
from app.schemas.question_rule import QuestionRuleRead
from app.schemas.survey_question import QuestionRead
from app.schemas.survey_section import SectionRead
from app.schemas.survey_template import TemplateRead


_UNSET_DESCRIPTION = object()


def serialize_template(
    db: Session,
    template: SurveyTemplate,
    content_set_id: int,
    *,
    name: str | None = None,
    description: str | None | object = _UNSET_DESCRIPTION,
    revision: int | None = None,
) -> TemplateRead:
    sections = list(
        db.scalars(
            select(SurveySection)
            .where(SurveySection.content_set_id == content_set_id)
            .order_by(SurveySection.position, SurveySection.id)
        ).all()
    )
    questions = list(
        db.scalars(
            select(SurveyQuestion)
            .where(SurveyQuestion.content_set_id == content_set_id)
            .order_by(SurveyQuestion.section_id, SurveyQuestion.position, SurveyQuestion.id)
        ).all()
    )
    options = list(
        db.scalars(
            select(QuestionOption)
            .where(QuestionOption.content_set_id == content_set_id)
            .order_by(QuestionOption.question_id, QuestionOption.position, QuestionOption.id)
        ).all()
    )
    rows = list(
        db.scalars(
            select(MatrixRow)
            .where(MatrixRow.content_set_id == content_set_id)
            .order_by(MatrixRow.question_id, MatrixRow.position, MatrixRow.id)
        ).all()
    )
    section_roles: dict[int, list[str]] = {}
    for record in db.scalars(
        select(SectionRoleVisibility)
        .join(SurveySection, SurveySection.id == SectionRoleVisibility.section_id)
        .where(SurveySection.content_set_id == content_set_id)
        .order_by(SectionRoleVisibility.section_id, SectionRoleVisibility.role)
    ).all():
        section_roles.setdefault(record.section_id, []).append(record.role)
    question_roles: dict[int, list[str]] = {}
    for record in db.scalars(
        select(QuestionRoleVisibility)
        .join(SurveyQuestion, SurveyQuestion.id == QuestionRoleVisibility.question_id)
        .where(SurveyQuestion.content_set_id == content_set_id)
        .order_by(QuestionRoleVisibility.question_id, QuestionRoleVisibility.role)
    ).all():
        question_roles.setdefault(record.question_id, []).append(record.role)

    options_by_question: dict[int, list[QuestionOptionRead]] = {}
    for option in options:
        options_by_question.setdefault(option.question_id, []).append(
            QuestionOptionRead.model_validate(option)
        )
    rows_by_question: dict[int, list[MatrixRowRead]] = {}
    for row in rows:
        rows_by_question.setdefault(row.question_id, []).append(MatrixRowRead.model_validate(row))
    questions_by_section: dict[int, list[QuestionRead]] = {}
    for question in questions:
        questions_by_section.setdefault(question.section_id, []).append(
            QuestionRead(
                id=question.id,
                section_id=question.section_id,
                code=question.code,
                question_type=question.question_type,
                prompt=question.prompt,
                is_required=question.is_required,
                comments_enabled=question.comments_enabled,
                comments_prompt=question.comments_prompt,
                min_choices=question.min_choices,
                max_choices=question.max_choices,
                max_length=question.max_length,
                scale_kind=question.scale_kind,
                option_filter_source_question_id=question.option_filter_source_question_id,
                position=question.position,
                roles=question_roles.get(question.id, []),
                options=options_by_question.get(question.id, []),
                matrix_rows=rows_by_question.get(question.id, []),
                created_at=question.created_at,
                updated_at=question.updated_at,
            )
        )
    section_reads = [
        SectionRead(
            id=section.id,
            title=section.title,
            description=section.description,
            position=section.position,
            roles=section_roles.get(section.id, []),
            questions=questions_by_section.get(section.id, []),
            created_at=section.created_at,
            updated_at=section.updated_at,
        )
        for section in sections
    ]
    rules = [
        QuestionRuleRead.model_validate(rule)
        for rule in db.scalars(
            select(QuestionRule)
            .where(QuestionRule.content_set_id == content_set_id)
            .order_by(QuestionRule.position, QuestionRule.id)
        ).all()
    ]
    return TemplateRead(
        id=template.id,
        name=name if name is not None else template.name,
        description=template.description if description is _UNSET_DESCRIPTION else description,
        status=template.status,
        revision=revision if revision is not None else template.revision,
        current_locked_version_id=template.current_locked_version_id,
        created_at=template.created_at,
        updated_at=template.updated_at,
        sections=section_reads,
        rules=rules,
    )


def canonical_content(db: Session, content_set_id: int) -> dict[str, object]:
    sections = list(db.scalars(select(SurveySection).where(SurveySection.content_set_id == content_set_id).order_by(SurveySection.position)).all())
    questions = list(db.scalars(select(SurveyQuestion).where(SurveyQuestion.content_set_id == content_set_id).order_by(SurveyQuestion.section_id, SurveyQuestion.position)).all())
    options = list(db.scalars(select(QuestionOption).where(QuestionOption.content_set_id == content_set_id).order_by(QuestionOption.question_id, QuestionOption.position)).all())
    rows = list(db.scalars(select(MatrixRow).where(MatrixRow.content_set_id == content_set_id).order_by(MatrixRow.question_id, MatrixRow.position)).all())
    section_roles = list(db.execute(select(SectionRoleVisibility.section_id, SectionRoleVisibility.role).join(SurveySection).where(SurveySection.content_set_id == content_set_id).order_by(SectionRoleVisibility.section_id, SectionRoleVisibility.role)).all())
    question_roles = list(db.execute(select(QuestionRoleVisibility.question_id, QuestionRoleVisibility.role).join(SurveyQuestion).where(SurveyQuestion.content_set_id == content_set_id).order_by(QuestionRoleVisibility.question_id, QuestionRoleVisibility.role)).all())
    rules = list(db.scalars(select(QuestionRule).where(QuestionRule.content_set_id == content_set_id).order_by(QuestionRule.position)).all())
    return {
        "sections": [{"id": x.id, "title": x.title, "description": x.description, "position": x.position} for x in sections],
        "questions": [{"id": x.id, "section_id": x.section_id, "code": x.code, "type": x.question_type, "prompt": x.prompt, "required": x.is_required, "comments": x.comments_enabled, "comments_prompt": x.comments_prompt, "min": x.min_choices, "max": x.max_choices, "max_length": x.max_length, "scale": x.scale_kind, "filter_source": x.option_filter_source_question_id, "position": x.position} for x in questions],
        "options": [{"id": x.id, "question_id": x.question_id, "label": x.label, "score": x.score, "exclusion": x.is_exclusion_option, "source_option_id": x.source_option_id, "position": x.position} for x in options],
        "rows": [{"id": x.id, "question_id": x.question_id, "code": x.code, "label": x.label, "position": x.position} for x in rows],
        "section_roles": [list(x) for x in section_roles],
        "question_roles": [list(x) for x in question_roles],
        "rules": [{"id": x.id, "source": x.source_question_id, "operator": x.operator, "option": x.comparison_option_id, "value": x.comparison_value, "action": x.action, "target_question": x.target_question_id, "target_section": x.target_section_id, "position": x.position} for x in rules],
    }


def content_hash(db: Session, content_set_id: int) -> str:
    encoded = json.dumps(canonical_content(db, content_set_id), sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def copy_content_set(db: Session, source_set_id: int, target_set_id: int) -> None:
    section_map: dict[int, int] = {}
    question_map: dict[int, int] = {}
    option_map: dict[int, int] = {}

    sections = list(db.scalars(select(SurveySection).where(SurveySection.content_set_id == source_set_id).order_by(SurveySection.position)).all())
    for source in sections:
        copied = SurveySection(content_set_id=target_set_id, title=source.title, description=source.description, position=source.position)
        db.add(copied)
        db.flush()
        section_map[source.id] = copied.id

    questions = list(db.scalars(select(SurveyQuestion).where(SurveyQuestion.content_set_id == source_set_id).order_by(SurveyQuestion.section_id, SurveyQuestion.position)).all())
    for source in questions:
        copied = SurveyQuestion(
            content_set_id=target_set_id, section_id=section_map[source.section_id], code=source.code,
            question_type=source.question_type, prompt=source.prompt, is_required=source.is_required,
            comments_enabled=source.comments_enabled, comments_prompt=source.comments_prompt,
            min_choices=source.min_choices, max_choices=source.max_choices, max_length=source.max_length,
            scale_kind=source.scale_kind, position=source.position,
        )
        db.add(copied)
        db.flush()
        question_map[source.id] = copied.id
    for source in questions:
        if source.option_filter_source_question_id is not None:
            db.get(SurveyQuestion, question_map[source.id]).option_filter_source_question_id = question_map[source.option_filter_source_question_id]

    options = list(db.scalars(select(QuestionOption).where(QuestionOption.content_set_id == source_set_id).order_by(QuestionOption.question_id, QuestionOption.position)).all())
    for source in options:
        copied = QuestionOption(
            content_set_id=target_set_id, question_id=question_map[source.question_id], label=source.label,
            score=source.score, is_exclusion_option=source.is_exclusion_option, position=source.position,
        )
        db.add(copied)
        db.flush()
        option_map[source.id] = copied.id
    for source in options:
        if source.source_option_id is not None:
            db.get(QuestionOption, option_map[source.id]).source_option_id = option_map[source.source_option_id]

    for source in db.scalars(select(MatrixRow).where(MatrixRow.content_set_id == source_set_id).order_by(MatrixRow.question_id, MatrixRow.position)).all():
        db.add(MatrixRow(content_set_id=target_set_id, question_id=question_map[source.question_id], code=source.code, label=source.label, position=source.position))
    for source in db.scalars(select(SectionRoleVisibility).join(SurveySection).where(SurveySection.content_set_id == source_set_id)).all():
        db.add(SectionRoleVisibility(section_id=section_map[source.section_id], role=source.role))
    for source in db.scalars(select(QuestionRoleVisibility).join(SurveyQuestion).where(SurveyQuestion.content_set_id == source_set_id)).all():
        db.add(QuestionRoleVisibility(question_id=question_map[source.question_id], role=source.role))
    for source in db.scalars(select(QuestionRule).where(QuestionRule.content_set_id == source_set_id).order_by(QuestionRule.position)).all():
        db.add(QuestionRule(
            content_set_id=target_set_id,
            source_question_id=question_map[source.source_question_id],
            operator=source.operator,
            comparison_option_id=option_map.get(source.comparison_option_id) if source.comparison_option_id else None,
            comparison_value=source.comparison_value,
            action=source.action,
            target_question_id=question_map.get(source.target_question_id) if source.target_question_id else None,
            target_section_id=section_map.get(source.target_section_id) if source.target_section_id else None,
            position=source.position,
        ))
    db.flush()
