from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Cookie, Depends, Header, Request, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import IntegrationError, SurveyError
from app.core.survey import ParticipantStatus
from app.db.session import get_db
from app.integrations.tvet_prime_client import TvetPrimeClient
from app.middleware.rate_limit import client_address, public_rate_limiter
from app.schemas.draft import DraftResponseEnvelope, DraftSaveRequest
from app.schemas.participant_record import (
    ParticipationResponse,
    RoleSelectionRequest,
    VerificationRequest,
)
from app.schemas.public_survey import PublicDefinitionResponse, PublicSurveyContextResponse
from app.schemas.submission import SubmissionData, SubmissionResponse
from app.services.draft_service import read_draft, save_draft
from app.services.identifier_service import (
    classify_and_normalize_identifier,
    identifier_hmac,
)
from app.services.participation_service import (
    as_utc,
    participant_from_session,
    participation_context,
    record_verified_participant,
    select_participant_role,
    start_participation,
)
from app.services.public_definition_service import public_definition
from app.services.public_survey_service import public_context, resolve_public_survey
from app.services.submission_service import submit_response
from app.services.verification_service import verify_respondent
from app.utils.tokens import hash_public_token


router = APIRouter(prefix="/public/surveys", tags=["public surveys"])
COOKIE_NAME = "survey_participation"


def _headers(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    response.headers["Referrer-Policy"] = "no-referrer"


def _origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in settings.cors_origins:
        raise SurveyError("origin_not_allowed", "This request origin is not allowed.", 403)


def _cookie_path(campaign_slug: str, institution_slug: str, public_token: str) -> str:
    return f"/api/v1/public/surveys/{campaign_slug}/{institution_slug}/{public_token}"


def _set_cookie(
    response: Response,
    *,
    raw_session: str,
    expires_at: datetime | None,
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
) -> None:
    now = datetime.now(UTC)
    expiry = as_utc(expires_at) or now
    response.set_cookie(
        COOKIE_NAME,
        raw_session,
        max_age=max(0, int((expiry - now).total_seconds())),
        expires=expiry,
        path=_cookie_path(campaign_slug, institution_slug, public_token),
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite="lax",
    )


def _client(request: Request) -> TvetPrimeClient:
    client = getattr(request.app.state, "tvet_prime_client", None)
    if client is None:
        raise SurveyError("verification_unavailable", "Verification is temporarily unavailable. Please try again.", 503)
    return client


def _rate(request: Request, bucket: str, key: str, *, limit: int, window: int) -> None:
    public_rate_limiter.enforce(
        f"{bucket}:{key}:{client_address(request)}", limit=limit, window_seconds=window
    )


@router.get(
    "/{campaign_slug}/{institution_slug}/{public_token}",
    response_model=PublicSurveyContextResponse,
)
def survey_context(
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    _rate(request, "public_context", hash_public_token(public_token)[:16], limit=120, window=60)
    resolution = resolve_public_survey(
        db,
        campaign_slug=campaign_slug,
        institution_slug=institution_slug,
        public_token=public_token,
    )
    _headers(response)
    return PublicSurveyContextResponse(
        data=public_context(resolution), request_id=request.state.request_id
    )


@router.post(
    "/{campaign_slug}/{institution_slug}/{public_token}/verify",
    response_model=ParticipationResponse,
)
def survey_verify(
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
    payload: VerificationRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    _origin(request)
    resolution = resolve_public_survey(
        db,
        campaign_slug=campaign_slug,
        institution_slug=institution_slug,
        public_token=public_token,
    )
    identifier = classify_and_normalize_identifier(payload.identifier)
    identifier_digest = identifier_hmac(
        secret=settings.identifier_hash_secret,
        campaign_institution_id=resolution.distribution.id,
        institution_domain=resolution.distribution.institution_domain_snapshot,
        identifier_type=identifier.identifier_type,
        normalized_identifier=identifier.value,
    )
    address = client_address(request)
    public_rate_limiter.enforce(
        f"verify-ip:{resolution.distribution.id}:{address}", limit=8, window_seconds=900
    )
    public_rate_limiter.enforce(
        f"verify-identifier:{resolution.distribution.id}:{identifier_digest}",
        limit=5,
        window_seconds=900,
    )
    distribution_id = resolution.distribution.id
    trusted_domain = resolution.distribution.institution_domain_snapshot
    db.rollback()
    try:
        verification = verify_respondent(
            _client(request),
            trusted_institution_domain=trusted_domain,
            identifier=identifier.value,
            request_id=request.state.request_id,
        )
    except IntegrationError:
        raise SurveyError(
            "verification_unavailable",
            "Verification is temporarily unavailable. Please try again.",
            503,
        ) from None
    resolution = resolve_public_survey(
        db,
        campaign_slug=campaign_slug,
        institution_slug=institution_slug,
        public_token=public_token,
    )
    if resolution.distribution.id != distribution_id:
        raise SurveyError("survey_link_unavailable", "This survey link is unavailable.", 404)
    participant, raw_session = record_verified_participant(
        db, resolution, identifier=identifier, verification=verification
    )
    _set_cookie(
        response,
        raw_session=raw_session,
        expires_at=participant.session_expires_at,
        campaign_slug=campaign_slug,
        institution_slug=institution_slug,
        public_token=public_token,
    )
    _headers(response)
    return ParticipationResponse(
        data=participation_context(db, resolution, participant),
        request_id=request.state.request_id,
    )


@router.post(
    "/{campaign_slug}/{institution_slug}/{public_token}/role",
    response_model=ParticipationResponse,
)
def survey_role(
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
    payload: RoleSelectionRequest,
    request: Request,
    response: Response,
    survey_participation: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    _origin(request)
    _rate(request, "role", hash_public_token(public_token)[:16], limit=20, window=900)
    resolution = resolve_public_survey(db, campaign_slug=campaign_slug, institution_slug=institution_slug, public_token=public_token)
    participant = select_participant_role(
        db, resolution, raw_session=survey_participation, role=payload.role
    )
    assert survey_participation is not None
    _set_cookie(
        response,
        raw_session=survey_participation,
        expires_at=participant.session_expires_at,
        campaign_slug=campaign_slug,
        institution_slug=institution_slug,
        public_token=public_token,
    )
    _headers(response)
    return ParticipationResponse(data=participation_context(db, resolution, participant), request_id=request.state.request_id)


@router.get(
    "/{campaign_slug}/{institution_slug}/{public_token}/session",
    response_model=ParticipationResponse,
)
def survey_session(
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
    request: Request,
    response: Response,
    survey_participation: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    _rate(request, "session", hash_public_token(public_token)[:16], limit=120, window=60)
    resolution = resolve_public_survey(db, campaign_slug=campaign_slug, institution_slug=institution_slug, public_token=public_token)
    participant = participant_from_session(db, resolution, raw_session=survey_participation)
    _headers(response)
    return ParticipationResponse(data=participation_context(db, resolution, participant), request_id=request.state.request_id)


@router.post(
    "/{campaign_slug}/{institution_slug}/{public_token}/start",
    response_model=DraftResponseEnvelope,
)
def survey_start(
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
    request: Request,
    response: Response,
    survey_participation: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    _origin(request)
    _rate(request, "start", hash_public_token(public_token)[:16], limit=10, window=60)
    resolution = resolve_public_survey(db, campaign_slug=campaign_slug, institution_slug=institution_slug, public_token=public_token)
    participant, _ = start_participation(db, resolution, raw_session=survey_participation)
    _headers(response)
    return DraftResponseEnvelope(data=read_draft(db, resolution, participant), request_id=request.state.request_id)


@router.get(
    "/{campaign_slug}/{institution_slug}/{public_token}/definition",
    response_model=PublicDefinitionResponse,
)
def survey_definition(
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
    request: Request,
    response: Response,
    survey_participation: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    _rate(request, "definition", hash_public_token(public_token)[:16], limit=60, window=60)
    resolution = resolve_public_survey(db, campaign_slug=campaign_slug, institution_slug=institution_slug, public_token=public_token)
    participant = participant_from_session(db, resolution, raw_session=survey_participation)
    if participant.status not in {ParticipantStatus.NOT_STARTED.value, ParticipantStatus.IN_PROGRESS.value} or not participant.selected_role:
        raise SurveyError("questionnaire_unavailable", "Select a survey role before continuing.", 409)
    _headers(response)
    return PublicDefinitionResponse(data=public_definition(db, resolution, selected_role=participant.selected_role), request_id=request.state.request_id)


@router.get(
    "/{campaign_slug}/{institution_slug}/{public_token}/draft",
    response_model=DraftResponseEnvelope,
)
def survey_draft(
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
    request: Request,
    response: Response,
    survey_participation: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    _rate(request, "draft-read", hash_public_token(public_token)[:16], limit=120, window=60)
    resolution = resolve_public_survey(db, campaign_slug=campaign_slug, institution_slug=institution_slug, public_token=public_token)
    participant = participant_from_session(db, resolution, raw_session=survey_participation)
    _headers(response)
    return DraftResponseEnvelope(data=read_draft(db, resolution, participant), request_id=request.state.request_id)


@router.put(
    "/{campaign_slug}/{institution_slug}/{public_token}/draft",
    response_model=DraftResponseEnvelope,
)
def survey_draft_save(
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
    payload: DraftSaveRequest,
    request: Request,
    response: Response,
    survey_participation: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    _origin(request)
    _rate(request, "draft-save", hash_public_token(public_token)[:16], limit=120, window=60)
    resolution = resolve_public_survey(db, campaign_slug=campaign_slug, institution_slug=institution_slug, public_token=public_token)
    participant = participant_from_session(db, resolution, raw_session=survey_participation)
    _headers(response)
    return DraftResponseEnvelope(data=save_draft(db, resolution, participant, payload), request_id=request.state.request_id)


@router.post(
    "/{campaign_slug}/{institution_slug}/{public_token}/submit",
    response_model=SubmissionResponse,
)
def survey_submit(
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
    request: Request,
    response: Response,
    idempotency_key: str = Header(alias="Idempotency-Key"),
    survey_participation: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
):
    _origin(request)
    _rate(request, "submit", hash_public_token(public_token)[:16], limit=10, window=60)
    submit_response(
        db,
        campaign_slug=campaign_slug,
        institution_slug=institution_slug,
        public_token=public_token,
        raw_session=survey_participation,
        idempotency_key=idempotency_key,
    )
    _headers(response)
    return SubmissionResponse(data=SubmissionData(), request_id=request.state.request_id)
