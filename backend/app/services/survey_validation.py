from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.survey import QUESTION_CODE_PATTERN, QuestionType
from app.models.matrix_row import MatrixRow
from app.models.question_option import QuestionOption
from app.models.question_role_visibility import QuestionRoleVisibility
from app.models.section_role_visibility import SectionRoleVisibility
from app.models.survey_question import SurveyQuestion
from app.models.survey_section import SurveySection
from app.services.rule_engine import validate_rules


SCALE_TYPES = {
    QuestionType.RATING_SCALE.value, QuestionType.AGREEMENT_SCALE.value,
    QuestionType.SATISFACTION_SCALE.value, QuestionType.EASE_SCALE.value,
    QuestionType.FREQUENCY_SCALE.value, QuestionType.LIKELIHOOD_SCALE.value,
    QuestionType.MATRIX.value,
}
CHOICE_TYPES = {QuestionType.SINGLE_CHOICE.value, QuestionType.MULTIPLE_CHOICE.value, *SCALE_TYPES}


@dataclass(frozen=True)
class ValidationResult:
    errors: list[dict[str, object]]
    warnings: list[dict[str, object]]

    @property
    def valid(self) -> bool:
        return not self.errors


def _issue(code: str, message: str, entity_type: str | None = None, entity_id: int | None = None):
    return {"code": code, "message": message, "entity_type": entity_type, "entity_id": entity_id}


def validate_content_set(db: Session, content_set_id: int) -> ValidationResult:
    errors: list[dict[str, object]] = []
    warnings: list[dict[str, object]] = []
    sections = list(db.scalars(select(SurveySection).where(SurveySection.content_set_id == content_set_id).order_by(SurveySection.position)).all())
    questions = list(db.scalars(select(SurveyQuestion).where(SurveyQuestion.content_set_id == content_set_id).order_by(SurveyQuestion.section_id, SurveyQuestion.position)).all())
    options = list(db.scalars(select(QuestionOption).where(QuestionOption.content_set_id == content_set_id).order_by(QuestionOption.question_id, QuestionOption.position)).all())
    rows = list(db.scalars(select(MatrixRow).where(MatrixRow.content_set_id == content_set_id).order_by(MatrixRow.question_id, MatrixRow.position)).all())
    options_by_question: dict[int, list[QuestionOption]] = {}
    rows_by_question: dict[int, list[MatrixRow]] = {}
    for option in options:
        options_by_question.setdefault(option.question_id, []).append(option)
    for row in rows:
        rows_by_question.setdefault(row.question_id, []).append(row)

    if not sections:
        errors.append(_issue("template_has_no_sections", "Add at least one section before creating a version.", "template"))
    if sections and [section.position for section in sections] != list(range(1, len(sections) + 1)):
        errors.append(_issue("section_order_invalid", "Section positions must be contiguous.", "template"))
    if not any(question.question_type != QuestionType.INFORMATION_BLOCK.value for question in questions):
        errors.append(_issue("template_has_no_answerable_questions", "Add at least one answerable question.", "template"))

    all_codes: dict[str, tuple[str, int]] = {}
    for section in sections:
        section_questions = [question for question in questions if question.section_id == section.id]
        if [question.position for question in section_questions] != list(range(1, len(section_questions) + 1)):
            errors.append(_issue("question_order_invalid", "Question positions must be contiguous within their section.", "section", section.id))
        section_roles = set(db.scalars(select(SectionRoleVisibility.role).where(SectionRoleVisibility.section_id == section.id)).all())
        for question in section_questions:
            question_roles = set(db.scalars(select(QuestionRoleVisibility.role).where(QuestionRoleVisibility.question_id == question.id)).all())
            if section_roles and question_roles and not question_roles.issubset(section_roles):
                errors.append(_issue("question_roles_expand_section", "Question roles expand the parent section visibility.", "question", question.id))

            q_options = options_by_question.get(question.id, [])
            q_rows = rows_by_question.get(question.id, [])
            if [option.position for option in q_options] != list(range(1, len(q_options) + 1)):
                errors.append(_issue("option_order_invalid", "Option positions must be contiguous.", "question", question.id))
            if [row.position for row in q_rows] != list(range(1, len(q_rows) + 1)):
                errors.append(_issue("matrix_row_order_invalid", "Matrix row positions must be contiguous.", "question", question.id))

            if question.question_type == QuestionType.INFORMATION_BLOCK.value:
                if question.is_required or question.code or q_options or q_rows:
                    errors.append(_issue("information_block_invalid", "Information blocks cannot be required, coded, or contain answer records.", "question", question.id))
                continue
            if not question.code or not QUESTION_CODE_PATTERN.fullmatch(question.code):
                errors.append(_issue("question_code_invalid", "Answerable questions require a valid stable code.", "question", question.id))
            elif question.code in all_codes:
                errors.append(_issue("analytical_code_duplicate", f"Analytical code {question.code} is duplicated.", "question", question.id))
            else:
                all_codes[question.code] = ("question", question.id)

            if question.question_type in {QuestionType.SHORT_TEXT.value, QuestionType.LONG_TEXT.value} and q_options:
                errors.append(_issue("text_question_has_options", "Text questions cannot contain answer options.", "question", question.id))
            if question.question_type == QuestionType.SHORT_TEXT.value and (question.max_length is None or not 1 <= question.max_length <= 500):
                errors.append(_issue("short_text_length_invalid", "Short text requires a maximum length from 1 to 500.", "question", question.id))
            if question.question_type == QuestionType.LONG_TEXT.value and (question.max_length is None or not 1 <= question.max_length <= 5000):
                errors.append(_issue("long_text_length_invalid", "Long text requires a maximum length from 1 to 5000.", "question", question.id))

            selectable = [option for option in q_options if not option.is_exclusion_option]
            exclusions = [option for option in q_options if option.is_exclusion_option]
            if len(exclusions) > 1:
                errors.append(_issue("exclusion_option_duplicate", "A question may contain only one exclusion option.", "question", question.id))
            if any(option.score is not None for option in exclusions):
                errors.append(_issue("exclusion_option_scored", "Exclusion options cannot have scores.", "question", question.id))
            if question.question_type in {QuestionType.SINGLE_CHOICE.value, QuestionType.MULTIPLE_CHOICE.value} and len(selectable) < 2:
                errors.append(_issue("choice_options_insufficient", "Choice questions require at least two selectable options.", "question", question.id))
            if question.question_type in SCALE_TYPES:
                if len(selectable) != 5 or sorted(option.score for option in selectable if option.score is not None) != [1, 2, 3, 4, 5]:
                    errors.append(_issue("scale_options_invalid", "Five-point scales require exactly five scored options numbered 1 through 5.", "question", question.id))
            if question.question_type == QuestionType.MULTIPLE_CHOICE.value:
                if question.min_choices and question.max_choices and question.min_choices > question.max_choices:
                    errors.append(_issue("choice_limits_invalid", "Minimum choices cannot exceed maximum choices.", "question", question.id))
                if question.max_choices and question.max_choices > len(selectable):
                    errors.append(_issue("choice_max_exceeds_options", "Maximum choices exceeds the selectable option count.", "question", question.id))
            if question.question_type == QuestionType.MATRIX.value and not q_rows:
                errors.append(_issue("matrix_rows_required", "Matrix questions require at least one row.", "question", question.id))
            for row in q_rows:
                if not QUESTION_CODE_PATTERN.fullmatch(row.code):
                    errors.append(_issue("matrix_row_code_invalid", "Matrix rows require valid stable codes.", "matrix_row", row.id))
                elif row.code in all_codes:
                    errors.append(_issue("analytical_code_duplicate", f"Analytical code {row.code} is duplicated.", "matrix_row", row.id))
                else:
                    all_codes[row.code] = ("matrix_row", row.id)

            if question.option_filter_source_question_id:
                source = next((item for item in questions if item.id == question.option_filter_source_question_id), None)
                if question.question_type != QuestionType.SINGLE_CHOICE.value or source is None or source.question_type != QuestionType.MULTIPLE_CHOICE.value:
                    errors.append(_issue("option_filter_invalid", "Dependent options require a multiple-choice source and single-choice target.", "question", question.id))
                source_option_ids = {option.id for option in options_by_question.get(source.id, [])} if source else set()
                if any(option.source_option_id not in source_option_ids for option in q_options):
                    errors.append(_issue("option_mapping_invalid", "Every dependent option must map to an option on its configured source question.", "question", question.id))
            elif any(option.source_option_id is not None for option in q_options):
                errors.append(_issue("option_mapping_without_source", "Mapped options require a configured source question.", "question", question.id))

    errors.extend(validate_rules(db, content_set_id))
    return ValidationResult(errors=errors, warnings=warnings)
