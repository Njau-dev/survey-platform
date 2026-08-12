from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
import logging
from typing import Iterable, Literal
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import SurveyError
from app.core.survey import RuleAction, RuleOperator, SUPPORTED_ROLES, QuestionType
from app.models.campaign_institution import CampaignInstitution
from app.models.matrix_row import MatrixRow
from app.models.question_option import QuestionOption
from app.models.question_role_visibility import QuestionRoleVisibility
from app.models.question_rule import QuestionRule
from app.models.section_role_visibility import SectionRoleVisibility
from app.models.submitted_answer import SubmittedAnswer
from app.models.submitted_response import SubmittedResponse
from app.models.survey_campaign import SurveyCampaign
from app.models.survey_content_set import SurveyContentSet
from app.models.survey_question import SurveyQuestion
from app.models.survey_section import SurveySection
from app.models.survey_template import SurveyTemplate
from app.models.survey_version import SurveyVersion
from app.services.analytics_groups import group_definition


logger = logging.getLogger(__name__)
REPORTING_TIMEZONE = "Africa/Nairobi"
NAIROBI = ZoneInfo(REPORTING_TIMEZONE)
SCORE_TYPES = {
    QuestionType.RATING_SCALE.value,
    QuestionType.AGREEMENT_SCALE.value,
    QuestionType.SATISFACTION_SCALE.value,
    QuestionType.EASE_SCALE.value,
    QuestionType.FREQUENCY_SCALE.value,
    QuestionType.LIKELIHOOD_SCALE.value,
}
GROUPS = {"technical", "support", "training"}
DIMENSIONS = {"institution", "role", "department"}


@dataclass(frozen=True)
class AnalyticsFilters:
    campaign_institution_id: int | None = None
    role: str | None = None
    department_external_id: int | None = None
    department_unknown: bool = False
    date_from: date | None = None
    date_to: date | None = None


@dataclass(frozen=True)
class Definition:
    sections: list[SurveySection]
    questions: list[SurveyQuestion]
    options_by_question: dict[int, list[QuestionOption]]
    rows_by_question: dict[int, list[MatrixRow]]
    rules: list[QuestionRule]
    section_roles: dict[int, set[str]]
    question_roles: dict[int, set[str]]


@dataclass(frozen=True)
class AnalyticsContext:
    campaign: SurveyCampaign
    version: SurveyVersion
    template: SurveyTemplate
    content_set: SurveyContentSet
    distributions: dict[int, CampaignInstitution]
    responses: list[SubmittedResponse]
    definition: Definition
    filters: AnalyticsFilters


def _threshold() -> int:
    return settings.analytics_min_group_size


def safe_count(count: int) -> dict[str, object]:
    suppressed = 0 < count < _threshold()
    return {
        "count": None if suppressed else count,
        "suppressed": suppressed,
        "suppression_threshold": _threshold(),
        "display": f"Fewer than {_threshold()} responses" if suppressed else f"{count} responses",
    }


def suppress_buckets(
    buckets: list[dict[str, object]], *, hide_suppressed_labels: bool = False
) -> tuple[list[dict[str, object]], bool]:
    """Apply primary and complementary suppression without retaining hidden counts."""
    hidden = {index for index, item in enumerate(buckets) if 0 < int(item["_count"]) < _threshold()}
    if len(hidden) == 1:
        visible_positive = [
            (int(item["_count"]), index)
            for index, item in enumerate(buckets)
            if index not in hidden and int(item["_count"]) > 0
        ]
        if visible_positive:
            hidden.add(min(visible_positive)[1])

    result: list[dict[str, object]] = []
    hidden_groups_present = bool(hidden)
    for index, source in enumerate(buckets):
        count = int(source["_count"])
        if index in hidden and hide_suppressed_labels:
            continue
        item = {key: value for key, value in source.items() if key != "_count"}
        item.update(
            {
                "count": None if index in hidden else count,
                "suppressed": index in hidden,
                "display": (
                    "Withheld to protect a small group"
                    if index in hidden
                    else f"{count} responses"
                ),
            }
        )
        result.append(item)
    return result, hidden_groups_present


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _local_boundary(value: date, *, end: bool = False) -> datetime:
    local = datetime.combine(value + (timedelta(days=1) if end else timedelta()), time.min, NAIROBI)
    return local.astimezone(UTC).replace(tzinfo=None)


def _validate_filters(db: Session, campaign_id: int, filters: AnalyticsFilters) -> None:
    if filters.role is not None and filters.role not in SUPPORTED_ROLES:
        raise SurveyError("analytics_role_invalid", "Unsupported survey role.", 422)
    if filters.department_unknown and filters.department_external_id is not None:
        raise SurveyError(
            "analytics_department_filter_invalid",
            "Choose either a department or Not supplied, not both.",
            422,
        )
    if filters.date_from and filters.date_to and filters.date_from > filters.date_to:
        raise SurveyError("analytics_date_range_invalid", "date_from must not be later than date_to.", 422)
    if filters.campaign_institution_id is not None:
        exists = db.scalar(
            select(CampaignInstitution.id).where(
                CampaignInstitution.id == filters.campaign_institution_id,
                CampaignInstitution.campaign_id == campaign_id,
            )
        )
        if exists is None:
            raise SurveyError(
                "analytics_institution_invalid",
                "The institution distribution does not belong to this campaign.",
                422,
            )
    if filters.department_external_id is not None:
        exists = db.scalar(
            select(SubmittedResponse.id).where(
                SubmittedResponse.campaign_id == campaign_id,
                SubmittedResponse.department_external_id == filters.department_external_id,
            ).limit(1)
        )
        if exists is None:
            raise SurveyError(
                "analytics_department_invalid",
                "The department does not occur in this campaign's anonymous responses.",
                422,
            )


def _load_definition(db: Session, content_set_id: int) -> Definition:
    sections = list(
        db.scalars(
            select(SurveySection)
            .where(SurveySection.content_set_id == content_set_id)
            .order_by(SurveySection.position)
        ).all()
    )
    questions = list(
        db.scalars(
            select(SurveyQuestion)
            .where(SurveyQuestion.content_set_id == content_set_id)
            .order_by(SurveyQuestion.section_id, SurveyQuestion.position)
        ).all()
    )
    options_by_question: dict[int, list[QuestionOption]] = defaultdict(list)
    for option in db.scalars(
        select(QuestionOption)
        .where(QuestionOption.content_set_id == content_set_id)
        .order_by(QuestionOption.question_id, QuestionOption.position)
    ).all():
        options_by_question[option.question_id].append(option)
    rows_by_question: dict[int, list[MatrixRow]] = defaultdict(list)
    for row in db.scalars(
        select(MatrixRow)
        .where(MatrixRow.content_set_id == content_set_id)
        .order_by(MatrixRow.question_id, MatrixRow.position)
    ).all():
        rows_by_question[row.question_id].append(row)
    section_roles: dict[int, set[str]] = defaultdict(set)
    for section_id, role in db.execute(
        select(SectionRoleVisibility.section_id, SectionRoleVisibility.role)
        .join(SurveySection)
        .where(SurveySection.content_set_id == content_set_id)
    ).all():
        section_roles[section_id].add(role)
    question_roles: dict[int, set[str]] = defaultdict(set)
    for question_id, role in db.execute(
        select(QuestionRoleVisibility.question_id, QuestionRoleVisibility.role)
        .join(SurveyQuestion)
        .where(SurveyQuestion.content_set_id == content_set_id)
    ).all():
        question_roles[question_id].add(role)
    rules = list(
        db.scalars(
            select(QuestionRule)
            .where(QuestionRule.content_set_id == content_set_id)
            .order_by(QuestionRule.position)
        ).all()
    )
    return Definition(
        sections, questions, dict(options_by_question), dict(rows_by_question), rules,
        dict(section_roles), dict(question_roles),
    )


def load_context(db: Session, campaign_id: int, filters: AnalyticsFilters) -> AnalyticsContext:
    campaign = db.get(SurveyCampaign, campaign_id)
    if campaign is None:
        raise SurveyError("campaign_not_found", "Campaign not found.", 404)
    version = db.get(SurveyVersion, campaign.survey_version_id)
    if version is None:
        raise SurveyError("analytics_version_missing", "The campaign questionnaire version is unavailable.", 409)
    template = db.get(SurveyTemplate, version.template_id)
    content_set = db.scalar(
        select(SurveyContentSet).where(SurveyContentSet.survey_version_id == version.id)
    )
    if template is None or content_set is None:
        raise SurveyError("analytics_definition_missing", "The locked questionnaire definition is unavailable.", 409)
    _validate_filters(db, campaign_id, filters)
    distributions = {
        item.id: item
        for item in db.scalars(
            select(CampaignInstitution).where(CampaignInstitution.campaign_id == campaign_id)
        ).all()
    }
    statement = select(SubmittedResponse).where(SubmittedResponse.campaign_id == campaign_id)
    if filters.campaign_institution_id is not None:
        statement = statement.where(
            SubmittedResponse.campaign_institution_id == filters.campaign_institution_id
        )
    if filters.role is not None:
        statement = statement.where(SubmittedResponse.selected_role == filters.role)
    if filters.department_unknown:
        statement = statement.where(SubmittedResponse.department_external_id.is_(None))
    elif filters.department_external_id is not None:
        statement = statement.where(
            SubmittedResponse.department_external_id == filters.department_external_id
        )
    if filters.date_from:
        statement = statement.where(SubmittedResponse.submitted_at >= _local_boundary(filters.date_from))
    if filters.date_to:
        statement = statement.where(SubmittedResponse.submitted_at < _local_boundary(filters.date_to, end=True))
    responses = list(db.scalars(statement.order_by(SubmittedResponse.id)).all())
    return AnalyticsContext(
        campaign, version, template, content_set, distributions, responses,
        _load_definition(db, content_set.id), filters,
    )


def _filters_payload(filters: AnalyticsFilters) -> dict[str, object]:
    return {
        key: value.isoformat() if isinstance(value, date) else value
        for key, value in {
            "campaign_institution_id": filters.campaign_institution_id,
            "role": filters.role,
            "department_external_id": filters.department_external_id,
            "department_unknown": filters.department_unknown or None,
            "date_from": filters.date_from,
            "date_to": filters.date_to,
        }.items()
        if value is not None
    }


def _base_data(context: AnalyticsContext, *, exact_total: int | None = None) -> dict[str, object]:
    scope = safe_count(len(context.responses))
    return {
        "campaign": {
            "id": context.campaign.id,
            "name": context.campaign.name,
            "status": context.campaign.status,
            "version": context.version.version_label,
        },
        "filters": _filters_payload(context.filters),
        "reporting_timezone": REPORTING_TIMEZONE,
        "total_responses": exact_total,
        "response_count": scope["count"],
        "suppressed": scope["suppressed"],
        "suppression_threshold": _threshold(),
        "display": scope["display"],
    }


def _answer_maps(
    db: Session, responses: Iterable[SubmittedResponse]
) -> dict[int, dict[int, SubmittedAnswer]]:
    response_ids = [item.id for item in responses]
    result: dict[int, dict[int, SubmittedAnswer]] = defaultdict(dict)
    if not response_ids:
        return result
    for answer in db.scalars(
        select(SubmittedAnswer).where(SubmittedAnswer.submitted_response_id.in_(response_ids))
    ).all():
        result[answer.submitted_response_id][answer.question_id] = answer
    return result


def _answer_parts(answer: SubmittedAnswer | None) -> tuple[set[int], str]:
    value = answer.value_json if answer and isinstance(answer.value_json, dict) else {}
    option_ids: set[int] = set()
    if isinstance(value.get("option_id"), int):
        option_ids.add(int(value["option_id"]))
    raw_ids = value.get("option_ids")
    if isinstance(raw_ids, list):
        option_ids.update(int(item) for item in raw_ids if isinstance(item, int))
    text_value = value.get("text")
    return option_ids, text_value.strip() if isinstance(text_value, str) else ""


def _rule_matches(rule: QuestionRule, answer: SubmittedAnswer | None) -> bool:
    option_ids, text_value = _answer_parts(answer)
    answered = bool(option_ids or text_value)
    if rule.operator == RuleOperator.IS_ANSWERED.value:
        return answered
    if rule.operator == RuleOperator.IS_NOT_ANSWERED.value:
        return not answered
    if not answered:
        return False
    if rule.comparison_option_id is not None:
        contains = rule.comparison_option_id in option_ids
        return contains if rule.operator in {RuleOperator.EQUALS.value, RuleOperator.CONTAINS.value} else not contains
    candidate = text_value.casefold()
    comparison = (rule.comparison_value or "").strip().casefold()
    if rule.operator == RuleOperator.EQUALS.value:
        return candidate == comparison
    if rule.operator == RuleOperator.DOES_NOT_EQUAL.value:
        return candidate != comparison
    if rule.operator == RuleOperator.CONTAINS.value:
        return comparison in candidate
    return comparison not in candidate


def _visible_question_ids(
    definition: Definition, role: str, answers: dict[int, SubmittedAnswer]
) -> set[int]:
    role_sections = {
        section.id for section in definition.sections
        if not definition.section_roles.get(section.id) or role in definition.section_roles[section.id]
    }
    role_questions = {
        question.id for question in definition.questions
        if question.section_id in role_sections
        and (not definition.question_roles.get(question.id) or role in definition.question_roles[question.id])
    }
    show_sections = {
        rule.target_section_id for rule in definition.rules
        if rule.action == RuleAction.SHOW_SECTION.value
    }
    show_questions = {
        rule.target_question_id for rule in definition.rules
        if rule.action == RuleAction.SHOW_QUESTION.value
    }
    base_sections = role_sections - show_sections
    base_questions = role_questions - show_questions
    question_sections = {question.id: question.section_id for question in definition.questions}
    visible_sections = set(base_sections)
    visible_questions = {
        question_id for question_id in base_questions
        if question_sections[question_id] in visible_sections
    }
    for _ in range(len(definition.sections) + len(definition.questions) + 1):
        previous = (set(visible_sections), set(visible_questions))
        next_sections = set(base_sections)
        next_questions = set(base_questions)
        for rule in definition.rules:
            matches = rule.source_question_id in visible_questions and _rule_matches(
                rule, answers.get(rule.source_question_id)
            )
            if rule.action == RuleAction.SHOW_SECTION.value and matches and rule.target_section_id in role_sections:
                next_sections.add(rule.target_section_id)
            elif rule.action == RuleAction.HIDE_SECTION.value and matches:
                next_sections.discard(rule.target_section_id)
            elif rule.action == RuleAction.SHOW_QUESTION.value and matches and rule.target_question_id in role_questions:
                next_questions.add(rule.target_question_id)
            elif rule.action == RuleAction.HIDE_QUESTION.value and matches:
                next_questions.discard(rule.target_question_id)
        visible_sections = next_sections
        visible_questions = {
            question_id for question_id in next_questions
            if question_sections[question_id] in visible_sections
        }
        if previous == (visible_sections, visible_questions):
            break
    return visible_questions


def _question_by_code(context: AnalyticsContext, code: str) -> SurveyQuestion:
    question = next((item for item in context.definition.questions if item.code == code), None)
    if question is None or question.question_type == QuestionType.INFORMATION_BLOCK.value:
        raise SurveyError(
            "analytics_question_invalid",
            "The question does not belong to this campaign's locked questionnaire.",
            422,
        )
    return question


def _option_distribution(
    options: list[QuestionOption], counts: Counter[int], denominator: int
) -> list[dict[str, object]]:
    source = [
        {
            "option_id": option.id,
            "label": option.label,
            "score": option.score,
            "is_exclusion": option.is_exclusion_option,
            "_count": counts[option.id],
        }
        for option in options
    ]
    protected, _ = suppress_buckets(source)
    for item in protected:
        count = item["count"]
        item["percentage"] = (
            round(int(count) * 100 / denominator, 2)
            if count is not None and denominator
            else (0.0 if count == 0 and denominator else None)
        )
    return protected


def _question_metrics(
    context: AnalyticsContext,
    question: SurveyQuestion,
    answer_maps: dict[int, dict[int, SubmittedAnswer]],
) -> dict[str, object]:
    eligible = [
        response for response in context.responses
        if question.id in _visible_question_ids(
            context.definition, response.selected_role, answer_maps.get(response.id, {})
        )
    ]
    eligible_safe = safe_count(len(eligible))
    base: dict[str, object] = {
        "eligible": eligible_safe,
        "answered": safe_count(0),
        "metrics": None,
    }
    if eligible_safe["suppressed"]:
        return base
    answers = [
        answer_maps.get(response.id, {}).get(question.id) for response in eligible
    ]
    answers = [item for item in answers if item is not None]
    answered_safe = safe_count(len(answers))
    base["answered"] = answered_safe
    if answered_safe["suppressed"] or not answers:
        if not answers:
            base["metrics"] = {"options": [], "average": None, "matrix_rows": [], "text_available": False}
        return base

    options = context.definition.options_by_question.get(question.id, [])
    if question.question_type == QuestionType.MATRIX.value:
        rows = []
        for row in context.definition.rows_by_question.get(question.id, []):
            row_counts: Counter[int] = Counter()
            for answer in answers:
                value = answer.value_json if isinstance(answer.value_json, dict) else {}
                matrix = value.get("matrix")
                if not isinstance(matrix, list):
                    continue
                selected = next(
                    (
                        item.get("option_id") for item in matrix
                        if isinstance(item, dict) and item.get("row_id") == row.id
                    ),
                    None,
                )
                if isinstance(selected, int):
                    row_counts[selected] += 1
            row_answered = sum(row_counts.values())
            row_safe = safe_count(row_answered)
            scored_values = [
                option.score
                for option in options
                for _ in range(row_counts[option.id])
                if option.score is not None and not option.is_exclusion_option
            ]
            score_safe = safe_count(len(scored_values))
            rows.append(
                {
                    "row_id": row.id,
                    "code": row.code,
                    "label": row.label,
                    "answered": row_safe,
                    "average": (
                        round(sum(scored_values) / len(scored_values), 2)
                        if scored_values and not score_safe["suppressed"]
                        else None
                    ),
                    "valid_scored": score_safe,
                    "options": (
                        _option_distribution(options, row_counts, row_answered)
                        if row_answered and not row_safe["suppressed"] else None
                    ),
                }
            )
        base["metrics"] = {"matrix_rows": rows}
        return base

    if question.question_type in {QuestionType.SHORT_TEXT.value, QuestionType.LONG_TEXT.value}:
        base["metrics"] = {"text_available": True}
        return base

    counts: Counter[int] = Counter()
    for answer in answers:
        option_ids, _ = _answer_parts(answer)
        counts.update(option_ids)
    metrics: dict[str, object] = {
        "options": _option_distribution(options, counts, len(answers))
    }
    if question.question_type in SCORE_TYPES:
        scored_values = [
            option.score
            for option in options
            for _ in range(counts[option.id])
            if option.score is not None and not option.is_exclusion_option
        ]
        score_safe = safe_count(len(scored_values))
        metrics["valid_scored"] = score_safe
        metrics["average"] = (
            round(sum(scored_values) / len(scored_values), 2)
            if scored_values and not score_safe["suppressed"] else None
        )
    base["metrics"] = metrics
    return base


def overview(db: Session, campaign_id: int, filters: AnalyticsFilters) -> dict[str, object]:
    context = load_context(db, campaign_id, filters)
    campaign_total = len(
        db.scalars(
            select(SubmittedResponse.id).where(SubmittedResponse.campaign_id == campaign_id)
        ).all()
    )
    data = _base_data(context, exact_total=campaign_total)
    if data["suppressed"] or not context.responses:
        data.update({"kpis": None, "submissions_by_day": None})
        _log_view(campaign_id, "overview", bool(data["suppressed"]))
        return data
    answer_maps = _answer_maps(db, context.responses)
    kpis = []
    for code, label, row_code in (
        ("B1", "Overall satisfaction", None),
        ("B2", "Ease of use", None),
        ("B5", "Likelihood to recommend", None),
        ("F_PERFORMANCE", "System availability", "F_AVAILABILITY"),
    ):
        question = next(
            (item for item in context.definition.questions if item.code == code), None
        )
        if question is None:
            kpis.append(
                {
                    "code": row_code or code,
                    "label": label,
                    "available": False,
                    "average": None,
                    "valid_scored": safe_count(0),
                }
            )
            continue
        result = _question_metrics(context, question, answer_maps)
        average = None
        valid_scored = safe_count(0)
        metrics = result.get("metrics")
        if isinstance(metrics, dict) and row_code:
            row = next(
                (item for item in metrics.get("matrix_rows", []) if item["code"] == row_code),
                None,
            )
            if row:
                average, valid_scored = row["average"], row["valid_scored"]
        elif isinstance(metrics, dict):
            average = metrics.get("average")
            valid_scored = metrics.get("valid_scored", safe_count(0))
        kpis.append({"code": row_code or code, "label": label, "available": True, "average": average, "valid_scored": valid_scored})
    daily_counts = Counter(
        _as_utc(item.submitted_at).astimezone(NAIROBI).date().isoformat()
        for item in context.responses
    )
    daily, hidden = suppress_buckets(
        [{"date": value, "_count": count} for value, count in sorted(daily_counts.items())],
        hide_suppressed_labels=True,
    )
    data.update({"kpis": kpis, "submissions_by_day": daily, "hidden_days_present": hidden})
    _log_view(campaign_id, "overview", False)
    return data


def breakdown(
    db: Session,
    campaign_id: int,
    dimension: Literal["institution", "role", "department"],
    filters: AnalyticsFilters,
) -> dict[str, object]:
    if dimension not in DIMENSIONS:
        raise SurveyError("analytics_dimension_invalid", "Unsupported analytics dimension.", 422)
    context = load_context(db, campaign_id, filters)
    data = _base_data(context)
    if data["suppressed"] or not context.responses:
        data.update({"dimension": dimension, "buckets": None, "hidden_groups_present": False})
        _log_view(campaign_id, f"breakdown_{dimension}", bool(data["suppressed"]))
        return data
    counts: Counter[object] = Counter()
    if dimension == "institution":
        counts.update(item.campaign_institution_id for item in context.responses)
        source = [
            {
                "key": str(item.id),
                "label": item.institution_name_snapshot,
                "campaign_institution_id": item.id,
                "_count": counts[item.id],
            }
            for item in sorted(context.distributions.values(), key=lambda value: value.institution_name_snapshot.casefold())
        ]
    elif dimension == "role":
        counts.update(item.selected_role for item in context.responses)
        source = [
            {"key": role, "label": role.replace("_", " ").title(), "role": role, "_count": counts[role]}
            for role in SUPPORTED_ROLES
        ]
    else:
        keys = [
            (item.department_external_id, item.department_name_snapshot or "Not supplied")
            for item in context.responses
        ]
        counts.update(keys)
        source = [
            {
                "key": "unknown" if key[0] is None else str(key[0]),
                "label": key[1],
                "department_external_id": key[0],
                "department_unknown": key[0] is None,
                "_count": count,
            }
            for key, count in sorted(counts.items(), key=lambda item: item[0][1].casefold())
        ]
    protected, hidden = suppress_buckets(source, hide_suppressed_labels=dimension == "department")
    data.update({"dimension": dimension, "buckets": protected, "hidden_groups_present": hidden})
    _log_view(campaign_id, f"breakdown_{dimension}", False)
    return data


def question_detail(
    db: Session, campaign_id: int, question_code: str, filters: AnalyticsFilters
) -> dict[str, object]:
    context = load_context(db, campaign_id, filters)
    question = _question_by_code(context, question_code)
    section = next(item for item in context.definition.sections if item.id == question.section_id)
    data = _base_data(context)
    data["question"] = {
        "id": question.id,
        "code": question.code,
        "prompt": question.prompt,
        "question_type": question.question_type,
        "section_id": section.id,
        "section_title": section.title,
        "comments_enabled": question.comments_enabled,
    }
    data["result"] = None
    if not data["suppressed"]:
        data["result"] = _question_metrics(context, question, _answer_maps(db, context.responses))
    _log_view(campaign_id, "question_detail", bool(data["suppressed"]))
    return data


def question_list(
    db: Session,
    campaign_id: int,
    filters: AnalyticsFilters,
    *,
    section_id: int | None = None,
    group: str | None = None,
) -> dict[str, object]:
    if group is not None and group not in GROUPS:
        raise SurveyError("analytics_group_invalid", "Unsupported analytics group.", 422)
    context = load_context(db, campaign_id, filters)
    if section_id is not None and not any(item.id == section_id for item in context.definition.sections):
        raise SurveyError("analytics_section_invalid", "The section does not belong to this questionnaire.", 422)
    group_config = group_definition(context.template.seed_key, group) if group else None
    data = _base_data(context)
    data.update({"group": group, "group_available": group is None or group_config is not None})
    if group is not None and group_config is None:
        data["questions"] = []
        return data
    allowed_codes: set[str] | None = None
    matrix_rows: dict[str, tuple[str, ...]] = {}
    if group_config:
        allowed_codes = set(group_config.get("questions", ())) | set(group_config.get("matrix_rows", {}))
        matrix_rows = group_config.get("matrix_rows", {})  # type: ignore[assignment]
    selected = [
        question for question in context.definition.questions
        if question.question_type != QuestionType.INFORMATION_BLOCK.value
        and question.code is not None
        and (section_id is None or question.section_id == section_id)
        and (allowed_codes is None or question.code in allowed_codes)
    ]
    answer_maps = _answer_maps(db, context.responses) if not data["suppressed"] else {}
    section_map = {item.id: item for item in context.definition.sections}
    output = []
    for question in selected:
        result = None if data["suppressed"] else _question_metrics(context, question, answer_maps)
        if result and question.code in matrix_rows and isinstance(result.get("metrics"), dict):
            allowed_rows = set(matrix_rows[question.code])
            result["metrics"]["matrix_rows"] = [
                item for item in result["metrics"].get("matrix_rows", []) if item["code"] in allowed_rows
            ]
        output.append(
            {
                "code": question.code,
                "prompt": question.prompt,
                "question_type": question.question_type,
                "section_id": question.section_id,
                "section_title": section_map[question.section_id].title,
                "result": result,
            }
        )
    data["questions"] = output
    _log_view(campaign_id, f"questions_{group or 'all'}", bool(data["suppressed"]))
    return data


def comments(
    db: Session,
    campaign_id: int,
    filters: AnalyticsFilters,
    *,
    question_code: str | None,
    page: int,
    page_size: int,
    order: Literal["newest", "oldest"],
) -> dict[str, object]:
    context = load_context(db, campaign_id, filters)
    question = _question_by_code(context, question_code) if question_code else None
    data = _base_data(context)
    data["privacy_notice"] = (
        "Responses are anonymous, but respondents may voluntarily include identifying information "
        "in free-text comments."
    )
    data.update({"items": None, "has_more": False, "page": page})
    if data["suppressed"] or not context.responses:
        _log_view(campaign_id, "comments", bool(data["suppressed"]))
        return data
    response_map = {item.id: item for item in context.responses}
    question_map = {item.id: item for item in context.definition.questions}
    candidates: list[dict[str, object]] = []
    for answer_map in _answer_maps(db, context.responses).values():
        for answer in answer_map.values():
            current = question_map.get(answer.question_id)
            if current is None or (question and current.id != question.id):
                continue
            response = response_map[answer.submitted_response_id]
            local_date = _as_utc(response.submitted_at).astimezone(NAIROBI).date().isoformat()
            value = answer.value_json if isinstance(answer.value_json, dict) else {}
            text_value = value.get("text")
            if current.question_type in {QuestionType.SHORT_TEXT.value, QuestionType.LONG_TEXT.value} and isinstance(text_value, str) and text_value.strip():
                candidates.append(
                    {"question_code": current.code, "prompt": current.prompt, "kind": "answer", "text": text_value, "submitted_date": local_date, "_sort": response.submitted_at}
                )
            if answer.comment_text and answer.comment_text.strip():
                candidates.append(
                    {"question_code": current.code, "prompt": current.prompt, "kind": "comment", "text": answer.comment_text, "submitted_date": local_date, "_sort": response.submitted_at}
                )
    candidates.sort(key=lambda item: item["_sort"], reverse=order == "newest")
    start = (page - 1) * page_size
    selected = candidates[start : start + page_size + 1]
    data["has_more"] = len(selected) > page_size
    data["items"] = [
        {key: value for key, value in item.items() if key != "_sort"}
        for item in selected[:page_size]
    ]
    _log_view(campaign_id, "comments", False)
    return data


def _log_view(campaign_id: int, view: str, suppressed: bool) -> None:
    logger.info(
        "anonymous_analytics_viewed",
        extra={"campaign_id": campaign_id, "analytics_view": view, "suppressed": suppressed, "outcome": "success"},
    )
