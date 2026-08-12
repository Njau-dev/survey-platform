from __future__ import annotations

from datetime import UTC, datetime, timedelta
import hashlib
import logging
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.survey import ParticipantStatus
from app.models.draft_answer import DraftAnswer
from app.models.draft_response import DraftResponse
from app.models.participant_record import ParticipantRecord
from app.models.submitted_answer import SubmittedAnswer
from app.models.submitted_response import SubmittedResponse
from app.schemas.draft import DraftAnswerInput
from app.services.answer_validation_service import validate_answer_snapshot
from app.services.participation_service import as_utc
from app.services.public_survey_service import resolve_public_survey
from app.services.public_definition_service import locked_content_set


logger = logging.getLogger(__name__)


def _idempotency_hash(value: str) -> str:
    try:
        canonical = str(UUID(value))
    except (ValueError, AttributeError):
        raise SurveyError("idempotency_key_invalid", "A valid submission key is required.", 422) from None
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def submit_response(
    db: Session,
    *,
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
    raw_session: str | None,
    idempotency_key: str,
) -> None:
    key_hash = _idempotency_hash(idempotency_key)
    if not raw_session:
        raise SurveyError("participation_session_expired", "Your survey session expired. Please verify again to restore your progress.", 401)
    from app.services.identifier_service import hash_opaque_token

    session_hash = hash_opaque_token(raw_session)
    db.rollback()
    try:
        with db.begin():
            resolution = resolve_public_survey(
                db,
                campaign_slug=campaign_slug,
                institution_slug=institution_slug,
                public_token=public_token,
            )
            participant = db.scalar(
                select(ParticipantRecord)
                .where(
                    ParticipantRecord.session_token_hash == session_hash,
                    ParticipantRecord.campaign_institution_id == resolution.distribution.id,
                )
                .with_for_update()
            )
            now = datetime.now(UTC)
            if participant is None or (as_utc(participant.session_expires_at) or now) <= now:
                raise SurveyError("participation_session_expired", "Your survey session expired. Please verify again to restore your progress.", 401)
            if participant.status == ParticipantStatus.SUBMITTED.value:
                if participant.submission_idempotency_hash == key_hash:
                    return
                raise SurveyError("already_submitted", "A response has already been submitted for this survey.", 409)
            if participant.status != ParticipantStatus.IN_PROGRESS.value or not participant.selected_role:
                raise SurveyError("submission_unavailable", "Start the questionnaire before submitting it.", 409)
            draft = db.scalar(
                select(DraftResponse)
                .where(DraftResponse.participant_record_id == participant.id)
                .with_for_update()
            )
            if draft is None or draft.survey_version_id != resolution.version.id:
                raise SurveyError("submission_unavailable", "There is no saved questionnaire to submit.", 409)
            stored = list(
                db.scalars(
                    select(DraftAnswer)
                    .where(DraftAnswer.draft_response_id == draft.id)
                    .order_by(DraftAnswer.question_id)
                ).all()
            )
            content_set = locked_content_set(db, resolution)
            validated = validate_answer_snapshot(
                db,
                content_set_id=content_set.id,
                role=participant.selected_role,
                answer_inputs=[
                    DraftAnswerInput(
                        question_id=answer.question_id,
                        value=answer.value_json,
                        comment_text=answer.comment_text,
                    )
                    for answer in stored
                ],
                final=True,
            )
            submitted_at = now.replace(second=0, microsecond=0)
            submitted = SubmittedResponse(
                campaign_id=resolution.campaign.id,
                campaign_institution_id=resolution.distribution.id,
                survey_version_id=resolution.version.id,
                selected_role=participant.selected_role,
                department_external_id=participant.department_external_id,
                department_name_snapshot=participant.department_name_snapshot,
                submitted_at=submitted_at,
            )
            db.add(submitted)
            db.flush()
            db.add_all(
                [
                    SubmittedAnswer(
                        submitted_response_id=submitted.id,
                        question_id=answer.question_id,
                        value_json=answer.value,
                        comment_text=answer.comment_text,
                    )
                    for answer in validated.answers
                ]
            )
            db.execute(delete(DraftAnswer).where(DraftAnswer.draft_response_id == draft.id))
            db.delete(draft)
            participant.status = ParticipantStatus.SUBMITTED.value
            participant.submission_idempotency_hash = key_hash
            participant.completed_on = now.date()
            participant.selected_role = None
            participant.allowed_roles = None
            participant.role_selection_expires_at = None
            participant.department_external_id = None
            participant.department_name_snapshot = None
            participant.verified_at = None
            participant.started_at = None
            participant.last_activity_at = None
            replay_expiry = now + timedelta(hours=24)
            closes_at = as_utc(resolution.campaign.closes_at)
            participant.session_expires_at = min(replay_expiry, closes_at) if closes_at else replay_expiry
    except SurveyError:
        raise
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("submission_failed", "Your response could not be submitted. Nothing was lost; please retry.", 500) from None
    logger.info(
        "public_response_submitted",
        extra={"campaign_slug": campaign_slug, "outcome": "success"},
    )
