from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.survey import ParticipantStatus
from app.models.draft_answer import DraftAnswer
from app.models.draft_response import DraftResponse
from app.models.participant_record import ParticipantRecord
from app.models.survey_section import SurveySection
from app.schemas.draft import (
    DraftAnswerInput,
    DraftAnswerRead,
    DraftRead,
    DraftSaveRequest,
)
from app.services.answer_validation_service import validate_answer_snapshot
from app.services.public_survey_service import PublicSurveyResolution
from app.services.public_definition_service import locked_content_set


def _draft_for_participant(
    db: Session, participant_id: int, *, for_update: bool = False
) -> DraftResponse:
    statement = select(DraftResponse).where(DraftResponse.participant_record_id == participant_id)
    if for_update:
        statement = statement.with_for_update()
    draft = db.scalar(statement)
    if draft is None:
        raise SurveyError("draft_not_started", "Start the questionnaire before saving answers.", 409)
    return draft


def _stored_inputs(db: Session, draft_id: int) -> list[DraftAnswerInput]:
    return [
        DraftAnswerInput(
            question_id=answer.question_id,
            value=answer.value_json,
            comment_text=answer.comment_text,
        )
        for answer in db.scalars(
            select(DraftAnswer)
            .where(DraftAnswer.draft_response_id == draft_id)
            .order_by(DraftAnswer.question_id)
        ).all()
    ]


def read_draft(
    db: Session,
    resolution: PublicSurveyResolution,
    participant: ParticipantRecord,
) -> DraftRead:
    if participant.status != ParticipantStatus.IN_PROGRESS.value or not participant.selected_role:
        raise SurveyError("draft_unavailable", "There is no questionnaire in progress.", 409)
    draft = _draft_for_participant(db, participant.id)
    if draft.survey_version_id != resolution.version.id:
        raise SurveyError("draft_version_mismatch", "Your saved survey cannot be resumed.", 409)
    inputs = _stored_inputs(db, draft.id)
    content_set = locked_content_set(db, resolution)
    validated = validate_answer_snapshot(
        db,
        content_set_id=content_set.id,
        role=participant.selected_role,
        answer_inputs=inputs,
        final=False,
    )
    return DraftRead(
        revision=draft.revision,
        last_section_id=draft.last_section_id,
        last_saved_at=draft.last_saved_at,
        answers=[
            DraftAnswerRead(
                question_id=answer.question_id,
                value=answer.value,
                comment_text=answer.comment_text,
            )
            for answer in validated.answers
        ],
        visible_section_ids=validated.visibility.visible_section_ids,
        visible_question_ids=validated.visibility.visible_question_ids,
        available_option_ids=validated.visibility.available_option_ids,
        progress=validated.progress,
    )


def save_draft(
    db: Session,
    resolution: PublicSurveyResolution,
    participant: ParticipantRecord,
    payload: DraftSaveRequest,
) -> DraftRead:
    locked_participant = db.scalar(
        select(ParticipantRecord).where(ParticipantRecord.id == participant.id).with_for_update()
    )
    if (
        locked_participant is None
        or locked_participant.status != ParticipantStatus.IN_PROGRESS.value
        or not locked_participant.selected_role
    ):
        raise SurveyError("draft_unavailable", "There is no questionnaire in progress.", 409)
    draft = _draft_for_participant(db, locked_participant.id, for_update=True)
    if draft.revision != payload.expected_revision:
        raise SurveyError(
            "stale_draft_revision",
            "This survey was updated in another tab. Reload before continuing.",
            409,
        )
    if draft.survey_version_id != resolution.version.id:
        raise SurveyError("draft_version_mismatch", "Your saved survey cannot be resumed.", 409)
    content_set = locked_content_set(db, resolution)
    if payload.last_section_id is not None:
        section = db.get(SurveySection, payload.last_section_id)
        if section is None or section.content_set_id != content_set.id:
            raise SurveyError("draft_section_invalid", "The saved questionnaire section is invalid.", 422)
    validated = validate_answer_snapshot(
        db,
        content_set_id=content_set.id,
        role=locked_participant.selected_role,
        answer_inputs=payload.answers,
        final=False,
    )
    now = datetime.now(UTC)
    try:
        db.execute(delete(DraftAnswer).where(DraftAnswer.draft_response_id == draft.id))
        db.add_all(
            [
                DraftAnswer(
                    draft_response_id=draft.id,
                    question_id=answer.question_id,
                    value_json=answer.value,
                    comment_text=answer.comment_text,
                    updated_at=now,
                )
                for answer in validated.answers
            ]
        )
        draft.revision += 1
        draft.last_section_id = payload.last_section_id
        draft.last_saved_at = now
        locked_participant.last_activity_at = now
        db.commit()
        db.refresh(draft)
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("draft_save_failed", "Your progress could not be saved. Please retry.", 500) from None
    return DraftRead(
        revision=draft.revision,
        last_section_id=draft.last_section_id,
        last_saved_at=draft.last_saved_at,
        answers=[
            DraftAnswerRead(
                question_id=answer.question_id,
                value=answer.value,
                comment_text=answer.comment_text,
            )
            for answer in validated.answers
        ],
        visible_section_ids=validated.visibility.visible_section_ids,
        visible_question_ids=validated.visibility.visible_question_ids,
        available_option_ids=validated.visibility.available_option_ids,
        progress=validated.progress,
    )
