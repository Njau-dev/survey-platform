from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.models.survey_template import SurveyTemplate
from app.schemas.public_survey import (
    PublicDefinition,
    PublicMatrixRow,
    PublicOption,
    PublicQuestion,
    PublicRule,
    PublicSection,
)
from app.services.public_survey_service import PublicSurveyResolution
from app.services.rule_engine import evaluate_visibility
from app.services.survey_definition_service import content_hash, serialize_template
from app.services.template_service import version_content_set


def locked_content_set(db: Session, resolution: PublicSurveyResolution):
    content_set = version_content_set(db, resolution.version.id)
    if content_hash(db, content_set.id) != resolution.version.content_hash:
        raise SurveyError(
            "questionnaire_integrity_failed",
            "This questionnaire is temporarily unavailable.",
            503,
        )
    return content_set


def public_definition(
    db: Session, resolution: PublicSurveyResolution, *, selected_role: str
) -> PublicDefinition:
    content_set = locked_content_set(db, resolution)
    template = db.get(SurveyTemplate, resolution.version.template_id)
    if template is None:
        raise SurveyError("questionnaire_unavailable", "This questionnaire is unavailable.", 503)
    definition = serialize_template(
        db,
        template,
        content_set.id,
        name=resolution.version.snapshot_name,
        description=resolution.version.snapshot_description,
        revision=resolution.version.source_template_revision,
    )
    eligible_sections = [
        section for section in definition.sections if not section.roles or selected_role in section.roles
    ]
    eligible_questions = {
        question.id
        for section in eligible_sections
        for question in section.questions
        if not question.roles or selected_role in question.roles
    }
    eligible_section_ids = {section.id for section in eligible_sections}
    sections: list[PublicSection] = []
    for section in eligible_sections:
        questions = []
        for question in section.questions:
            if question.id not in eligible_questions:
                continue
            questions.append(
                PublicQuestion(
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
                    options=[
                        PublicOption(
                            id=option.id,
                            label=option.label,
                            is_exclusion_option=option.is_exclusion_option,
                            source_option_id=option.source_option_id,
                            position=option.position,
                        )
                        for option in question.options
                    ],
                    matrix_rows=[
                        PublicMatrixRow(
                            id=row.id,
                            code=row.code,
                            label=row.label,
                            position=row.position,
                        )
                        for row in question.matrix_rows
                    ],
                )
            )
        sections.append(
            PublicSection(
                id=section.id,
                title=section.title,
                description=section.description,
                position=section.position,
                questions=questions,
            )
        )
    rules = [
        PublicRule(
            id=rule.id,
            source_question_id=rule.source_question_id,
            operator=rule.operator,
            comparison_option_id=rule.comparison_option_id,
            comparison_value=rule.comparison_value,
            action=rule.action,
            target_question_id=rule.target_question_id,
            target_section_id=rule.target_section_id,
            position=rule.position,
        )
        for rule in definition.rules
        if rule.source_question_id in eligible_questions
        and (
            rule.target_question_id in eligible_questions
            if rule.target_question_id is not None
            else rule.target_section_id in eligible_section_ids
        )
    ]
    visibility = evaluate_visibility(db, content_set.id, role=selected_role, answers=[])
    return PublicDefinition(
        campaign_name=resolution.campaign.name,
        institution_name=resolution.distribution.institution_name_snapshot,
        questionnaire_name=resolution.version.snapshot_name,
        questionnaire_description=resolution.version.snapshot_description,
        version_label=resolution.version.version_label,
        selected_role=selected_role,
        sections=sections,
        rules=rules,
        initial_visible_section_ids=visibility.visible_section_ids,
        initial_visible_question_ids=visibility.visible_question_ids,
        available_option_ids=visibility.available_option_ids,
    )
