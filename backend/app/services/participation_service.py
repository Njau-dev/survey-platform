from __future__ import annotations

from datetime import UTC, datetime, timedelta
import logging
import secrets

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import SurveyError
from app.core.survey import ParticipantStatus, SUPPORTED_ROLES
from app.integrations.tvet_prime_client import RespondentVerificationResult
from app.models.draft_response import DraftResponse
from app.models.participant_record import ParticipantRecord
from app.schemas.participant_record import ParticipationContext
from app.services.identifier_service import (
    ClassifiedIdentifier,
    hash_opaque_token,
    identifier_hmac,
)
from app.services.public_survey_service import PublicSurveyResolution


logger = logging.getLogger(__name__)
ROLE_SELECTION_LIFETIME = timedelta(minutes=15)
NORMAL_SESSION_LIFETIME = timedelta(days=30)
SUBMITTED_REPLAY_LIFETIME = timedelta(hours=24)


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _capped_expiry(
    campaign_closes_at: datetime | None, lifetime: timedelta, *, now: datetime
) -> datetime:
    expiry = now + lifetime
    closes_at = as_utc(campaign_closes_at)
    return min(expiry, closes_at) if closes_at is not None else expiry


def _new_session(participant: ParticipantRecord, closes_at: datetime | None, *, now: datetime) -> str:
    raw = secrets.token_urlsafe(32)
    participant.session_token_hash = hash_opaque_token(raw)
    lifetime = (
        ROLE_SELECTION_LIFETIME
        if participant.status == ParticipantStatus.PENDING_ROLE_SELECTION.value
        else SUBMITTED_REPLAY_LIFETIME
        if participant.status == ParticipantStatus.SUBMITTED.value
        else NORMAL_SESSION_LIFETIME
    )
    participant.session_expires_at = _capped_expiry(closes_at, lifetime, now=now)
    return raw


def _validated_roles(result: RespondentVerificationResult) -> list[str]:
    if not result.verified:
        raise SurveyError(
            "unable_to_verify",
            "We could not verify those details. Check them and try again.",
            422,
        )
    if result.institution is None or result.respondent is None:
        raise SurveyError("verification_unavailable", "Verification is temporarily unavailable. Please try again.", 503)
    roles = result.respondent.roles
    if not roles or len(roles) != len(set(roles)) or any(role not in SUPPORTED_ROLES for role in roles):
        raise SurveyError("verification_unavailable", "Verification is temporarily unavailable. Please try again.", 503)
    return roles


def record_verified_participant(
    db: Session,
    resolution: PublicSurveyResolution,
    *,
    identifier: ClassifiedIdentifier,
    verification: RespondentVerificationResult,
) -> tuple[ParticipantRecord, str]:
    roles = _validated_roles(verification)
    assert verification.institution is not None and verification.respondent is not None
    if verification.institution.domain != resolution.distribution.institution_domain_snapshot:
        raise SurveyError("verification_unavailable", "Verification is temporarily unavailable. Please try again.", 503)
    digest = identifier_hmac(
        secret=settings.identifier_hash_secret,
        campaign_institution_id=resolution.distribution.id,
        institution_domain=resolution.distribution.institution_domain_snapshot,
        identifier_type=identifier.identifier_type,
        normalized_identifier=identifier.value,
    )
    now = datetime.now(UTC)
    participant = db.scalar(
        select(ParticipantRecord).where(
            ParticipantRecord.campaign_institution_id == resolution.distribution.id,
            ParticipantRecord.identifier_hash == digest,
        )
    )
    created = participant is None
    if participant is None:
        participant = ParticipantRecord(
            campaign_institution_id=resolution.distribution.id,
            identifier_type=identifier.identifier_type,
            identifier_hash=digest,
            status=ParticipantStatus.NOT_STARTED.value,
            created_at=now,
        )
        db.add(participant)
        try:
            db.flush()
        except IntegrityError:
            db.rollback()
            participant = db.scalar(
                select(ParticipantRecord).where(
                    ParticipantRecord.campaign_institution_id == resolution.distribution.id,
                    ParticipantRecord.identifier_hash == digest,
                )
            )
            if participant is None:
                raise SurveyError("verification_failed", "Verification could not be completed. Please retry.", 500) from None
            created = False

    if participant.status == ParticipantStatus.IN_PROGRESS.value:
        if participant.selected_role not in roles:
            raise SurveyError(
                "participation_support_required",
                "Your survey role has changed. Please contact your institution before continuing.",
                409,
            )
    elif participant.status != ParticipantStatus.SUBMITTED.value:
        department = verification.respondent.department
        participant.department_external_id = department.external_id if department else None
        participant.department_name_snapshot = department.name if department else None
        if len(roles) == 1:
            participant.status = ParticipantStatus.NOT_STARTED.value
            participant.selected_role = roles[0]
            participant.allowed_roles = None
            participant.role_selection_expires_at = None
        else:
            participant.status = ParticipantStatus.PENDING_ROLE_SELECTION.value
            participant.selected_role = None
            participant.allowed_roles = roles
            participant.role_selection_expires_at = now + ROLE_SELECTION_LIFETIME
        participant.verified_at = now
        participant.last_activity_at = now

    raw_session = _new_session(participant, resolution.campaign.closes_at, now=now)
    try:
        db.commit()
        db.refresh(participant)
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("verification_failed", "Verification could not be completed. Please retry.", 500) from None
    logger.info(
        "public_participant_verified",
        extra={
            "campaign_id": resolution.campaign.id,
            "campaign_institution_id": resolution.distribution.id,
            "participant_state": participant.status,
            "new_participant": created,
            "outcome": "success",
        },
    )
    return participant, raw_session


def participant_from_session(
    db: Session,
    resolution: PublicSurveyResolution,
    *,
    raw_session: str | None,
    for_update: bool = False,
) -> ParticipantRecord:
    if not raw_session or len(raw_session) > 160:
        raise SurveyError("participation_session_expired", "Your survey session expired. Please verify again to restore your progress.", 401)
    statement = select(ParticipantRecord).where(
        ParticipantRecord.session_token_hash == hash_opaque_token(raw_session),
        ParticipantRecord.campaign_institution_id == resolution.distribution.id,
    )
    if for_update:
        statement = statement.with_for_update()
    participant = db.scalar(statement)
    now = datetime.now(UTC)
    if participant is None or (as_utc(participant.session_expires_at) or now) <= now:
        raise SurveyError("participation_session_expired", "Your survey session expired. Please verify again to restore your progress.", 401)
    return participant


def select_participant_role(
    db: Session,
    resolution: PublicSurveyResolution,
    *,
    raw_session: str | None,
    role: str,
) -> ParticipantRecord:
    participant = participant_from_session(db, resolution, raw_session=raw_session, for_update=True)
    now = datetime.now(UTC)
    if participant.status != ParticipantStatus.PENDING_ROLE_SELECTION.value:
        raise SurveyError("role_selection_unavailable", "A role cannot be selected in the current survey state.", 409)
    if (as_utc(participant.role_selection_expires_at) or now) <= now:
        participant.allowed_roles = None
        participant.role_selection_expires_at = None
        db.commit()
        raise SurveyError("role_selection_expired", "Verification expired. Please verify again.", 401)
    if role not in (participant.allowed_roles or []):
        raise SurveyError("survey_role_invalid", "Select one of the verified survey roles.", 422)
    participant.selected_role = role
    participant.allowed_roles = None
    participant.role_selection_expires_at = None
    participant.status = ParticipantStatus.NOT_STARTED.value
    participant.last_activity_at = now
    participant.session_expires_at = _capped_expiry(
        resolution.campaign.closes_at, NORMAL_SESSION_LIFETIME, now=now
    )
    db.commit()
    db.refresh(participant)
    return participant


def start_participation(
    db: Session,
    resolution: PublicSurveyResolution,
    *,
    raw_session: str | None,
) -> tuple[ParticipantRecord, DraftResponse]:
    participant = participant_from_session(db, resolution, raw_session=raw_session, for_update=True)
    if participant.status == ParticipantStatus.SUBMITTED.value:
        raise SurveyError("already_submitted", "A response has already been submitted for this survey.", 409)
    if participant.status == ParticipantStatus.PENDING_ROLE_SELECTION.value or not participant.selected_role:
        raise SurveyError("role_selection_required", "Select your survey role before continuing.", 409)
    draft = db.scalar(
        select(DraftResponse).where(DraftResponse.participant_record_id == participant.id).with_for_update()
    )
    now = datetime.now(UTC)
    if draft is None:
        draft = DraftResponse(
            participant_record_id=participant.id,
            survey_version_id=resolution.version.id,
            revision=1,
            last_saved_at=now,
        )
        db.add(draft)
    elif draft.survey_version_id != resolution.version.id:
        raise SurveyError("draft_version_mismatch", "Your saved survey cannot be resumed.", 409)
    participant.status = ParticipantStatus.IN_PROGRESS.value
    participant.started_at = participant.started_at or now
    participant.last_activity_at = now
    db.commit()
    db.refresh(draft)
    db.refresh(participant)
    return participant, draft


def participation_context(
    db: Session,
    resolution: PublicSurveyResolution,
    participant: ParticipantRecord,
) -> ParticipationContext:
    resume = db.scalar(
        select(DraftResponse.id).where(DraftResponse.participant_record_id == participant.id).limit(1)
    ) is not None
    return ParticipationContext(
        status=participant.status,
        campaign_name=resolution.campaign.name,
        institution_name=resolution.distribution.institution_name_snapshot,
        department_name=participant.department_name_snapshot,
        selected_role=participant.selected_role,
        allowed_roles=participant.allowed_roles or [],
        role_selection_expires_at=participant.role_selection_expires_at,
        resume_available=resume,
    )
