from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import UTC
import io
import logging
from typing import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import SurveyError
from app.core.survey import QuestionType
from app.models.submitted_answer import SubmittedAnswer
from app.services.analytics_service import AnalyticsFilters, NAIROBI, load_context
from app.services.audit_service import AuditActor, record_event


logger = logging.getLogger(__name__)
BASE_HEADERS = (
    "CAMPAIGN",
    "INSTITUTION",
    "SURVEY_VERSION",
    "ROLE",
    "DEPARTMENT",
    "SUBMITTED_DATE",
)
TEXT_TYPES = {QuestionType.SHORT_TEXT.value, QuestionType.LONG_TEXT.value}


def protect_csv_cell(value: object | None) -> str:
    if value is None:
        return ""
    text = str(value).replace("\x00", "")
    meaningful = text.lstrip()
    if text.startswith(("\t", "\r")) or (meaningful and meaningful[0] in "=+-@"):
        return "'" + text
    return text


def _csv_line(values: list[object | None]) -> bytes:
    buffer = io.StringIO(newline="")
    csv.writer(buffer, lineterminator="\r\n").writerow(
        [protect_csv_cell(value) for value in values]
    )
    return buffer.getvalue().encode("utf-8")


def build_response_csv(
    db: Session, campaign_id: int, *, include_free_text: bool, actor: AuditActor | None = None
) -> tuple[str, Iterator[bytes]]:
    context = load_context(db, campaign_id, AnalyticsFilters())
    response_count = len(context.responses)
    threshold = settings.export_min_cohort_size
    cohorts = Counter(
        (
            response.campaign_institution_id,
            response.selected_role,
            response.department_external_id,
        )
        for response in context.responses
    )
    if response_count < threshold or any(count < threshold for count in cohorts.values()):
        logger.warning(
            "anonymous_export_blocked",
            extra={
                "campaign_id": campaign_id,
                "operation": "responses_csv",
                "outcome": "blocked",
                "error_category": "export_privacy_threshold_not_met",
            },
        )
        raise SurveyError(
            "export_privacy_threshold_not_met",
            "This export is unavailable because the anonymous privacy threshold is not met.",
            409,
        )

    question_order = []
    questions_by_section: dict[int, list[object]] = defaultdict(list)
    for question in context.definition.questions:
        questions_by_section[question.section_id].append(question)
    for section in context.definition.sections:
        question_order.extend(sorted(questions_by_section[section.id], key=lambda item: item.position))

    headers: list[str] = list(BASE_HEADERS)
    column_plan: list[tuple[str, int, int | None]] = []
    for question in question_order:
        if question.question_type == QuestionType.INFORMATION_BLOCK.value or not question.code:
            continue
        if question.question_type == QuestionType.MATRIX.value:
            for row in context.definition.rows_by_question.get(question.id, []):
                headers.append(row.code)
                column_plan.append(("matrix", question.id, row.id))
        elif question.question_type not in TEXT_TYPES or include_free_text:
            headers.append(question.code)
            column_plan.append(("answer", question.id, None))
        if include_free_text and question.comments_enabled:
            headers.append(f"{question.code}__COMMENT")
            column_plan.append(("comment", question.id, None))

    response_ids = [response.id for response in context.responses]
    answers: dict[int, dict[int, SubmittedAnswer]] = defaultdict(dict)
    if response_ids:
        for answer in db.scalars(
            select(SubmittedAnswer).where(
                SubmittedAnswer.submitted_response_id.in_(response_ids)
            )
        ).all():
            answers[answer.submitted_response_id][answer.question_id] = answer

    option_labels = {
        option.id: option.label
        for options in context.definition.options_by_question.values()
        for option in options
    }
    option_positions = {
        option.id: option.position
        for options in context.definition.options_by_question.values()
        for option in options
    }

    def serialize_answer(kind: str, answer: SubmittedAnswer | None, row_id: int | None) -> str:
        if answer is None:
            return ""
        if kind == "comment":
            return answer.comment_text or ""
        value = answer.value_json if isinstance(answer.value_json, dict) else {}
        if kind == "matrix":
            matrix = value.get("matrix")
            if isinstance(matrix, list):
                option_id = next(
                    (
                        item.get("option_id") for item in matrix
                        if isinstance(item, dict) and item.get("row_id") == row_id
                    ),
                    None,
                )
                return option_labels.get(option_id, "")
            return ""
        if isinstance(value.get("text"), str):
            return value["text"]
        if isinstance(value.get("option_id"), int):
            return option_labels.get(value["option_id"], "")
        option_ids = value.get("option_ids")
        if isinstance(option_ids, list):
            ordered = sorted(
                (item for item in option_ids if isinstance(item, int)),
                key=lambda item: option_positions.get(item, 0),
            )
            return " | ".join(option_labels.get(item, "") for item in ordered)
        return ""

    def stream() -> Iterator[bytes]:
        yield b"\xef\xbb\xbf"
        yield _csv_line(headers)
        for response in context.responses:
            distribution = context.distributions[response.campaign_institution_id]
            submitted_at = (
                response.submitted_at.replace(tzinfo=UTC)
                if response.submitted_at.tzinfo is None
                else response.submitted_at.astimezone(UTC)
            )
            row: list[object | None] = [
                context.campaign.name,
                distribution.institution_name_snapshot,
                context.version.version_label,
                response.selected_role,
                response.department_name_snapshot or "Not supplied",
                submitted_at.astimezone(NAIROBI).date().isoformat(),
            ]
            response_answers = answers.get(response.id, {})
            row.extend(
                serialize_answer(kind, response_answers.get(question_id), row_id)
                for kind, question_id, row_id in column_plan
            )
            yield _csv_line(row)

    logger.info(
        "anonymous_export_generated",
        extra={
            "campaign_id": campaign_id,
            "operation": "responses_csv",
            "outcome": "success",
            "export_included_free_text": include_free_text,
            "export_row_count": response_count,
        },
    )
    if actor is not None:
        record_event(
            db,
            actor=actor,
            action="csv_export_generated",
            entity_type="survey_campaign",
            entity_id=context.campaign.id,
            entity_label=context.campaign.name,
            details={"row_count": response_count, "include_free_text": include_free_text},
        )
        db.commit()
    return f"{context.campaign.slug}-responses.csv", stream()
