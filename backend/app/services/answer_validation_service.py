from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.survey import QuestionType
from app.models.matrix_row import MatrixRow
from app.models.question_option import QuestionOption
from app.models.survey_question import SurveyQuestion
from app.schemas.draft import DraftAnswerInput, DraftProgress
from app.services.rule_engine import PreviewResult, evaluate_visibility


SINGLE_TYPES = {
    QuestionType.SINGLE_CHOICE.value,
    QuestionType.RATING_SCALE.value,
    QuestionType.AGREEMENT_SCALE.value,
    QuestionType.SATISFACTION_SCALE.value,
    QuestionType.EASE_SCALE.value,
    QuestionType.FREQUENCY_SCALE.value,
    QuestionType.LIKELIHOOD_SCALE.value,
}
TEXT_TYPES = {QuestionType.SHORT_TEXT.value, QuestionType.LONG_TEXT.value}


@dataclass(frozen=True)
class RuntimeAnswer:
    question_id: int
    option_ids: list[int]
    text: str | None


@dataclass(frozen=True)
class CanonicalAnswer:
    question_id: int
    value: dict[str, object] | None
    comment_text: str | None


@dataclass(frozen=True)
class ValidatedAnswers:
    answers: list[CanonicalAnswer]
    visibility: PreviewResult
    progress: DraftProgress


def _invalid(details: list[dict[str, object]]) -> SurveyError:
    return SurveyError(
        "submission_invalid",
        "Please complete the highlighted required questions.",
        422,
        details,
    )


def _issue(question_id: int, code: str, message: str) -> dict[str, object]:
    return {
        "code": code,
        "path": f"answers.{question_id}",
        "question_id": question_id,
        "message": message,
    }


def _integer(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else None


def _parse_value(
    question: SurveyQuestion,
    value: dict[str, object] | None,
    *,
    options: dict[int, QuestionOption],
    rows: dict[int, MatrixRow],
) -> tuple[dict[str, object] | None, RuntimeAnswer, bool, list[dict[str, object]]]:
    issues: list[dict[str, object]] = []
    question_options = {item.id: item for item in options.values() if item.question_id == question.id}
    question_rows = {item.id: item for item in rows.values() if item.question_id == question.id}
    empty = RuntimeAnswer(question.id, [], None)
    if question.question_type == QuestionType.INFORMATION_BLOCK.value:
        if value is not None:
            issues.append(_issue(question.id, "information_answer_forbidden", "Information blocks cannot be answered."))
        return None, empty, False, issues
    if value is None:
        return None, empty, False, issues

    if question.question_type in SINGLE_TYPES:
        if set(value) != {"option_id"} or (option_id := _integer(value.get("option_id"))) is None:
            issues.append(_issue(question.id, "answer_shape_invalid", "Select one answer option."))
            return None, empty, False, issues
        if option_id not in question_options:
            issues.append(_issue(question.id, "answer_option_invalid", "The selected answer is not valid for this question."))
        return {"option_id": option_id}, RuntimeAnswer(question.id, [option_id], None), True, issues

    if question.question_type == QuestionType.MULTIPLE_CHOICE.value:
        raw_ids = value.get("option_ids")
        if set(value) != {"option_ids"} or not isinstance(raw_ids, list):
            issues.append(_issue(question.id, "answer_shape_invalid", "Select one or more answer options."))
            return None, empty, False, issues
        option_ids = [_integer(item) for item in raw_ids]
        if any(item is None for item in option_ids) or len(option_ids) != len(set(option_ids)):
            issues.append(_issue(question.id, "answer_options_invalid", "Selected answers must be unique valid options."))
            return None, empty, False, issues
        selected = sorted(item for item in option_ids if item is not None)
        if any(item not in question_options for item in selected):
            issues.append(_issue(question.id, "answer_option_invalid", "A selected answer is not valid for this question."))
        exclusion = [item for item in selected if question_options.get(item) and question_options[item].is_exclusion_option]
        if exclusion and len(selected) != 1:
            issues.append(_issue(question.id, "exclusion_option_conflict", "This answer cannot be combined with another option."))
        if question.max_choices is not None and len(selected) > question.max_choices:
            issues.append(_issue(question.id, "maximum_choices_exceeded", f"Select no more than {question.max_choices} answers."))
        return {"option_ids": selected}, RuntimeAnswer(question.id, selected, None), bool(selected), issues

    if question.question_type in TEXT_TYPES:
        raw_text = value.get("text")
        if set(value) != {"text"} or not isinstance(raw_text, str):
            issues.append(_issue(question.id, "answer_shape_invalid", "Enter a text response."))
            return None, empty, False, issues
        answer_text = raw_text.strip()
        if question.max_length is not None and len(answer_text) > question.max_length:
            issues.append(_issue(question.id, "answer_too_long", f"Use no more than {question.max_length} characters."))
        return {"text": answer_text}, RuntimeAnswer(question.id, [], answer_text), bool(answer_text), issues

    if question.question_type == QuestionType.MATRIX.value:
        raw_matrix = value.get("matrix")
        if set(value) != {"matrix"} or not isinstance(raw_matrix, list):
            issues.append(_issue(question.id, "answer_shape_invalid", "Provide one answer for each matrix row."))
            return None, empty, False, issues
        canonical_rows: list[dict[str, int]] = []
        seen: set[int] = set()
        for entry in raw_matrix:
            if not isinstance(entry, dict) or set(entry) != {"row_id", "option_id"}:
                issues.append(_issue(question.id, "matrix_answer_invalid", "A matrix answer is malformed."))
                continue
            row_id = _integer(entry.get("row_id"))
            option_id = _integer(entry.get("option_id"))
            if row_id is None or option_id is None or row_id in seen:
                issues.append(_issue(question.id, "matrix_answer_invalid", "Matrix rows must have one unique valid answer."))
                continue
            seen.add(row_id)
            if row_id not in question_rows or option_id not in question_options:
                issues.append(_issue(question.id, "matrix_answer_invalid", "A matrix row or option does not belong to this question."))
            canonical_rows.append({"row_id": row_id, "option_id": option_id})
        canonical_rows.sort(key=lambda item: item["row_id"])
        return {"matrix": canonical_rows}, empty, bool(canonical_rows), issues

    issues.append(_issue(question.id, "question_type_unsupported", "This question type is not supported."))
    return None, empty, False, issues


def validate_answer_snapshot(
    db: Session,
    *,
    content_set_id: int,
    role: str,
    answer_inputs: list[DraftAnswerInput],
    final: bool,
) -> ValidatedAnswers:
    questions = list(
        db.scalars(
            select(SurveyQuestion)
            .where(SurveyQuestion.content_set_id == content_set_id)
            .order_by(SurveyQuestion.section_id, SurveyQuestion.position)
        ).all()
    )
    question_map = {question.id: question for question in questions}
    options = {
        option.id: option
        for option in db.scalars(
            select(QuestionOption).where(QuestionOption.content_set_id == content_set_id)
        ).all()
    }
    rows = {
        row.id: row
        for row in db.scalars(select(MatrixRow).where(MatrixRow.content_set_id == content_set_id)).all()
    }
    seen_questions: set[int] = set()
    canonical: dict[int, CanonicalAnswer] = {}
    runtime: list[RuntimeAnswer] = []
    answered: dict[int, bool] = {}
    issues: list[dict[str, object]] = []
    for incoming in answer_inputs:
        if incoming.question_id in seen_questions:
            issues.append(_issue(incoming.question_id, "duplicate_answer", "Each question may appear only once."))
            continue
        seen_questions.add(incoming.question_id)
        question = question_map.get(incoming.question_id)
        if question is None:
            issues.append(_issue(incoming.question_id, "question_invalid", "This question does not belong to the questionnaire."))
            continue
        comment = incoming.comment_text.strip() if incoming.comment_text else None
        if comment and not question.comments_enabled:
            issues.append(_issue(question.id, "comment_forbidden", "Comments are not enabled for this question."))
        value, runtime_answer, has_value, value_issues = _parse_value(
            question, incoming.value, options=options, rows=rows
        )
        issues.extend(value_issues)
        runtime.append(runtime_answer)
        answered[question.id] = has_value
        if value is not None or comment:
            canonical[question.id] = CanonicalAnswer(question.id, value, comment)
    if issues:
        raise _invalid(issues)

    visibility = evaluate_visibility(db, content_set_id, role=role, answers=runtime)
    visible_ids = set(visibility.visible_question_ids)
    filtered: list[CanonicalAnswer] = []
    for question_id, answer in canonical.items():
        if question_id not in visible_ids:
            if final:
                issues.append(_issue(question_id, "hidden_answer_forbidden", "A hidden question cannot be submitted."))
            continue
        question = question_map[question_id]
        available = set(visibility.available_option_ids.get(question_id, []))
        value = answer.value or {}
        selected: set[int] = set()
        if "option_id" in value:
            selected.add(int(value["option_id"]))
        if "option_ids" in value:
            selected.update(int(item) for item in value["option_ids"] if isinstance(item, int))
        if "matrix" in value:
            selected.update(int(item["option_id"]) for item in value["matrix"] if isinstance(item, dict))
        if not selected.issubset(available):
            issues.append(_issue(question_id, "dependent_option_invalid", "A selected option is no longer available."))
            continue
        filtered.append(answer)

    completed_units = 0
    total_units = 0
    matrix_answered_rows: dict[int, int] = {}
    for answer in filtered:
        if answer.value and "matrix" in answer.value:
            matrix_answered_rows[answer.question_id] = len(answer.value["matrix"])
    for question in questions:
        if question.id not in visible_ids or question.question_type == QuestionType.INFORMATION_BLOCK.value:
            continue
        if question.is_required:
            if question.question_type == QuestionType.MATRIX.value:
                row_count = sum(1 for row in rows.values() if row.question_id == question.id)
                total_units += row_count
                completed_units += min(matrix_answered_rows.get(question.id, 0), row_count)
                if final and matrix_answered_rows.get(question.id, 0) != row_count:
                    issues.append(_issue(question.id, "required_matrix_incomplete", "Answer every required matrix row."))
            else:
                total_units += 1
                if answered.get(question.id, False):
                    completed_units += 1
                elif final:
                    issues.append(_issue(question.id, "required_answer_missing", "This question is required."))
        if question.question_type == QuestionType.MULTIPLE_CHOICE.value and answered.get(question.id, False):
            answer = canonical.get(question.id)
            selection_count = len((answer.value or {}).get("option_ids", [])) if answer else 0
            if final and question.min_choices is not None and selection_count < question.min_choices:
                issues.append(_issue(question.id, "minimum_choices_not_met", f"Select at least {question.min_choices} answers."))
    if issues:
        raise _invalid(issues)
    percent = 100 if total_units == 0 else round(completed_units * 100 / total_units)
    return ValidatedAnswers(
        answers=filtered,
        visibility=visibility,
        progress=DraftProgress(
            completed_units=completed_units,
            total_units=total_units,
            percent=percent,
        ),
    )
