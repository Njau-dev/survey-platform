from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.survey import MAX_RULES, RuleAction, RuleOperator, SUPPORTED_ROLES, QuestionType
from app.models.question_option import QuestionOption
from app.models.question_role_visibility import QuestionRoleVisibility
from app.models.question_rule import QuestionRule
from app.models.section_role_visibility import SectionRoleVisibility
from app.models.survey_question import SurveyQuestion
from app.models.survey_section import SurveySection
from app.services.builder_service import _commit, _editable_context
from app.services.audit_service import AuditActor
from app.services.template_service import touch


ANSWERED_OPERATORS = {RuleOperator.IS_ANSWERED.value, RuleOperator.IS_NOT_ANSWERED.value}
SINGLE_TYPES = {
    QuestionType.SINGLE_CHOICE.value, QuestionType.RATING_SCALE.value,
    QuestionType.AGREEMENT_SCALE.value, QuestionType.SATISFACTION_SCALE.value,
    QuestionType.EASE_SCALE.value, QuestionType.FREQUENCY_SCALE.value,
    QuestionType.LIKELIHOOD_SCALE.value,
}


def _issue(code: str, message: str, rule_id: int | None = None) -> dict[str, object]:
    return {"code": code, "message": message, "entity_type": "rule", "entity_id": rule_id}


def validate_rule(db: Session, rule: QuestionRule) -> list[dict[str, object]]:
    issues: list[dict[str, object]] = []
    source = db.get(SurveyQuestion, rule.source_question_id)
    if source is None or source.content_set_id != rule.content_set_id:
        return [_issue("rule_source_invalid", "The source question is missing or belongs to another questionnaire.", rule.id)]
    if source.question_type in {QuestionType.INFORMATION_BLOCK.value, QuestionType.MATRIX.value}:
        issues.append(_issue("rule_source_type_invalid", "Information blocks and matrix questions cannot be conditional-rule sources.", rule.id))

    option = db.get(QuestionOption, rule.comparison_option_id) if rule.comparison_option_id else None
    if rule.operator in ANSWERED_OPERATORS:
        if rule.comparison_option_id is not None or (rule.comparison_value or "").strip():
            issues.append(_issue("rule_comparison_not_allowed", "Answered operators cannot have a comparison value.", rule.id))
    elif source.question_type in SINGLE_TYPES:
        if rule.operator not in {RuleOperator.EQUALS.value, RuleOperator.DOES_NOT_EQUAL.value}:
            issues.append(_issue("rule_operator_invalid", "Single-choice and scale questions support equals operators only.", rule.id))
        if option is None or option.question_id != source.id:
            issues.append(_issue("rule_option_invalid", "The comparison option must belong to the source question.", rule.id))
    elif source.question_type == QuestionType.MULTIPLE_CHOICE.value:
        if rule.operator not in {RuleOperator.CONTAINS.value, RuleOperator.DOES_NOT_CONTAIN.value}:
            issues.append(_issue("rule_operator_invalid", "Multiple-choice questions support contains operators only.", rule.id))
        if option is None or option.question_id != source.id:
            issues.append(_issue("rule_option_invalid", "The comparison option must belong to the source question.", rule.id))
    elif source.question_type in {QuestionType.SHORT_TEXT.value, QuestionType.LONG_TEXT.value}:
        if rule.operator not in {
            RuleOperator.EQUALS.value, RuleOperator.DOES_NOT_EQUAL.value,
            RuleOperator.CONTAINS.value, RuleOperator.DOES_NOT_CONTAIN.value,
        }:
            issues.append(_issue("rule_operator_invalid", "This operator is not supported by text questions.", rule.id))
        if not (rule.comparison_value or "").strip():
            issues.append(_issue("rule_value_required", "Text comparisons require a value.", rule.id))

    target = None
    if rule.target_question_id is not None:
        target = db.get(SurveyQuestion, rule.target_question_id)
        if target is None or target.content_set_id != rule.content_set_id:
            issues.append(_issue("rule_target_invalid", "The target question is missing or belongs to another questionnaire.", rule.id))
        if rule.action not in {RuleAction.SHOW_QUESTION.value, RuleAction.HIDE_QUESTION.value}:
            issues.append(_issue("rule_action_target_mismatch", "Question targets require a question action.", rule.id))
        if target and target.id == source.id:
            issues.append(_issue("rule_self_target", "A question cannot target itself.", rule.id))
    elif rule.target_section_id is not None:
        target = db.get(SurveySection, rule.target_section_id)
        if target is None or target.content_set_id != rule.content_set_id:
            issues.append(_issue("rule_target_invalid", "The target section is missing or belongs to another questionnaire.", rule.id))
        if rule.action not in {RuleAction.SHOW_SECTION.value, RuleAction.HIDE_SECTION.value}:
            issues.append(_issue("rule_action_target_mismatch", "Section targets require a section action.", rule.id))
        if target and target.id == source.section_id:
            issues.append(_issue("rule_source_inside_target", "A question cannot control visibility of its own section.", rule.id))
    else:
        issues.append(_issue("rule_target_missing", "A conditional rule requires a target.", rule.id))
    return issues


def validate_rules(db: Session, content_set_id: int) -> list[dict[str, object]]:
    rules = list(db.scalars(select(QuestionRule).where(QuestionRule.content_set_id == content_set_id).order_by(QuestionRule.position)).all())
    issues = [issue for rule in rules for issue in validate_rule(db, rule)]
    target_actions: dict[tuple[str, int], set[str]] = defaultdict(set)
    graph: dict[tuple[str, int], set[tuple[str, int]]] = defaultdict(set)
    section_questions: dict[int, list[int]] = defaultdict(list)
    for question_id, section_id in db.execute(select(SurveyQuestion.id, SurveyQuestion.section_id).where(SurveyQuestion.content_set_id == content_set_id)).all():
        section_questions[section_id].append(question_id)
    for rule in rules:
        if rule.target_question_id:
            target = ("question", rule.target_question_id)
            graph[("question", rule.source_question_id)].add(target)
        elif rule.target_section_id:
            target = ("section", rule.target_section_id)
            graph[("question", rule.source_question_id)].add(target)
            for question_id in section_questions[rule.target_section_id]:
                graph[target].add(("question", question_id))
        else:
            continue
        target_actions[target].add("show" if rule.action.startswith("show_") else "hide")
    for target, actions in target_actions.items():
        if len(actions) > 1:
            issues.append(_issue("rule_actions_conflict", f"Target {target[0]} {target[1]} mixes show and hide rules."))

    visiting: set[tuple[str, int]] = set()
    visited: set[tuple[str, int]] = set()

    def visit(node: tuple[str, int]) -> bool:
        if node in visiting:
            return True
        if node in visited:
            return False
        visiting.add(node)
        if any(visit(child) for child in graph.get(node, set())):
            return True
        visiting.remove(node)
        visited.add(node)
        return False

    if any(visit(node) for node in list(graph) if node not in visited):
        issues.append(_issue("rule_cycle_detected", "Conditional rules contain a circular visibility dependency."))
    return issues


def create_rule(db: Session, source_question_id: int, payload, *, actor: AuditActor | None = None):
    source = db.get(SurveyQuestion, source_question_id)
    if source is None:
        raise SurveyError("question_not_found", "Survey question not found.", 404)
    template = _editable_context(db, source.content_set_id, payload.expected_revision)
    count = db.scalar(select(func.count()).select_from(QuestionRule).where(QuestionRule.content_set_id == source.content_set_id)) or 0
    if count >= MAX_RULES:
        raise SurveyError("rule_limit_reached", f"A template may contain at most {MAX_RULES} conditional rules.", 422)
    rule = QuestionRule(
        content_set_id=source.content_set_id, source_question_id=source.id,
        operator=payload.operator.value, comparison_option_id=payload.comparison_option_id,
        comparison_value=payload.comparison_value.strip() if payload.comparison_value else None,
        action=payload.action.value, target_question_id=payload.target_question_id,
        target_section_id=payload.target_section_id, position=count + 1,
    )
    db.add(rule)
    db.flush()
    issues = validate_rule(db, rule)
    if issues:
        db.rollback()
        raise SurveyError("rule_invalid", "The conditional rule is invalid.", 422, issues)
    if validate_rules(db, source.content_set_id):
        issues = validate_rules(db, source.content_set_id)
        db.rollback()
        raise SurveyError("rule_set_invalid", "The conditional rules are invalid.", 422, issues)
    touch(template)
    _commit(db, "rule_create_failed", "The conditional rule could not be created.", actor=actor, template=template, operation="rule_created")
    return template


def update_rule(db: Session, rule_id: int, payload, *, actor: AuditActor | None = None):
    rule = db.get(QuestionRule, rule_id)
    if rule is None:
        raise SurveyError("rule_not_found", "Conditional rule not found.", 404)
    template = _editable_context(db, rule.content_set_id, payload.expected_revision)
    rule.operator = payload.operator.value
    rule.comparison_option_id = payload.comparison_option_id
    rule.comparison_value = payload.comparison_value.strip() if payload.comparison_value else None
    rule.action = payload.action.value
    rule.target_question_id = payload.target_question_id
    rule.target_section_id = payload.target_section_id
    issues = validate_rules(db, rule.content_set_id)
    if issues:
        db.rollback()
        raise SurveyError("rule_set_invalid", "The conditional rules are invalid.", 422, issues)
    touch(template)
    _commit(db, "rule_update_failed", "The conditional rule could not be updated.", actor=actor, template=template, operation="rule_updated")
    return template


def delete_rule(db: Session, rule_id: int, *, expected_revision: int, actor: AuditActor | None = None):
    rule = db.get(QuestionRule, rule_id)
    if rule is None:
        raise SurveyError("rule_not_found", "Conditional rule not found.", 404)
    template = _editable_context(db, rule.content_set_id, expected_revision)
    content_set_id = rule.content_set_id
    db.delete(rule)
    db.flush()
    remaining = list(db.scalars(select(QuestionRule).where(QuestionRule.content_set_id == content_set_id).order_by(QuestionRule.position)).all())
    for item in remaining:
        item.position = -item.id
    db.flush()
    for position, item in enumerate(remaining, start=1):
        item.position = position
    touch(template)
    _commit(db, "rule_delete_failed", "The conditional rule could not be deleted.", actor=actor, template=template, operation="rule_deleted")
    return template


@dataclass(frozen=True)
class PreviewResult:
    visible_section_ids: list[int]
    visible_question_ids: list[int]
    available_option_ids: dict[int, list[int]]


def _matches(rule: QuestionRule, answer) -> bool:
    option_ids = set(answer.option_ids) if answer else set()
    text = (answer.text or "").strip() if answer else ""
    answered = bool(option_ids or text)
    if rule.operator == RuleOperator.IS_ANSWERED.value:
        return answered
    if rule.operator == RuleOperator.IS_NOT_ANSWERED.value:
        return not answered
    if not answered:
        return False
    if rule.comparison_option_id is not None:
        contains = rule.comparison_option_id in option_ids
        return contains if rule.operator in {RuleOperator.EQUALS.value, RuleOperator.CONTAINS.value} else not contains
    comparison = (rule.comparison_value or "").strip().casefold()
    candidate = text.casefold()
    if rule.operator == RuleOperator.EQUALS.value:
        return candidate == comparison
    if rule.operator == RuleOperator.DOES_NOT_EQUAL.value:
        return candidate != comparison
    if rule.operator == RuleOperator.CONTAINS.value:
        return comparison in candidate
    return comparison not in candidate


def evaluate_visibility(db: Session, content_set_id: int, *, role: str, answers: list[object]) -> PreviewResult:
    if role not in SUPPORTED_ROLES:
        raise SurveyError("survey_role_invalid", "Unsupported survey role.", 422)
    sections = list(db.scalars(select(SurveySection).where(SurveySection.content_set_id == content_set_id)).all())
    questions = list(db.scalars(select(SurveyQuestion).where(SurveyQuestion.content_set_id == content_set_id)).all())
    rules = list(db.scalars(select(QuestionRule).where(QuestionRule.content_set_id == content_set_id).order_by(QuestionRule.position)).all())
    issues = validate_rules(db, content_set_id)
    if issues:
        raise SurveyError("rule_set_invalid", "The questionnaire contains invalid conditional rules.", 422, issues)
    section_roles: dict[int, set[str]] = defaultdict(set)
    for section_id, value in db.execute(select(SectionRoleVisibility.section_id, SectionRoleVisibility.role).join(SurveySection).where(SurveySection.content_set_id == content_set_id)).all():
        section_roles[section_id].add(value)
    question_roles: dict[int, set[str]] = defaultdict(set)
    for question_id, value in db.execute(select(QuestionRoleVisibility.question_id, QuestionRoleVisibility.role).join(SurveyQuestion).where(SurveyQuestion.content_set_id == content_set_id)).all():
        question_roles[question_id].add(value)
    role_sections = {section.id for section in sections if not section_roles[section.id] or role in section_roles[section.id]}
    role_questions = {
        question.id for question in questions
        if question.section_id in role_sections and (not question_roles[question.id] or role in question_roles[question.id])
    }
    show_sections = {rule.target_section_id for rule in rules if rule.action == RuleAction.SHOW_SECTION.value}
    show_questions = {rule.target_question_id for rule in rules if rule.action == RuleAction.SHOW_QUESTION.value}
    base_sections = role_sections - show_sections
    base_questions = role_questions - show_questions
    visible_sections = set(base_sections)
    visible_questions = {
        question_id
        for question_id in base_questions
        if next(question for question in questions if question.id == question_id).section_id
        in visible_sections
    }
    answer_map = {answer.question_id: answer for answer in answers}
    for _ in range(len(sections) + len(questions) + 1):
        previous = (set(visible_sections), set(visible_questions))
        next_sections = set(base_sections)
        next_questions = set(base_questions)
        for rule in rules:
            source_visible = rule.source_question_id in visible_questions
            matches = source_visible and _matches(rule, answer_map.get(rule.source_question_id))
            if rule.action == RuleAction.SHOW_SECTION.value and matches and rule.target_section_id in role_sections:
                next_sections.add(rule.target_section_id)
            elif rule.action == RuleAction.HIDE_SECTION.value and matches:
                next_sections.discard(rule.target_section_id)
            elif rule.action == RuleAction.SHOW_QUESTION.value and matches and rule.target_question_id in role_questions:
                next_questions.add(rule.target_question_id)
            elif rule.action == RuleAction.HIDE_QUESTION.value and matches:
                next_questions.discard(rule.target_question_id)
        visible_sections = next_sections
        question_sections = {question.id: question.section_id for question in questions}
        visible_questions = {
            question_id
            for question_id in next_questions
            if question_sections[question_id] in visible_sections
        }
        if previous == (visible_sections, visible_questions):
            break

    selected_by_question = {
        answer.question_id: set(answer.option_ids)
        for answer in answers
        if answer.question_id in visible_questions
    }
    available: dict[int, list[int]] = {}
    all_options = list(
        db.scalars(
            select(QuestionOption)
            .where(QuestionOption.content_set_id == content_set_id)
            .order_by(QuestionOption.question_id, QuestionOption.position)
        ).all()
    )
    options_by_question: dict[int, list[QuestionOption]] = defaultdict(list)
    for option in all_options:
        options_by_question[option.question_id].append(option)
    for question in questions:
        options = options_by_question[question.id]
        if question.option_filter_source_question_id:
            selected = selected_by_question.get(question.option_filter_source_question_id, set())
            options = [option for option in options if option.source_option_id in selected]
        available[question.id] = [option.id for option in options]
    return PreviewResult(sorted(visible_sections), sorted(visible_questions), available)
