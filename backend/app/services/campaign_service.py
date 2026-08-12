from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import logging
import re

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.config import settings
from app.core.survey import CampaignStatus, VersionStatus
from app.models.campaign_institution import CampaignInstitution
from app.models.institution import Institution
from app.models.survey_campaign import SurveyCampaign
from app.models.survey_template import SurveyTemplate
from app.models.survey_version import SurveyVersion
from app.schemas.campaign_institution import CampaignInstitutionRead
from app.schemas.survey_campaign import CampaignRead, CampaignSummary, CampaignVersionSummary
from app.services.survey_definition_service import content_hash
from app.services.survey_validation import validate_content_set
from app.services.template_service import version_content_set
from app.services.audit_service import AuditActor, record_event
from app.utils.tokens import (
    build_public_url,
    campaign_slug,
    decrypt_public_token,
    hash_public_token,
)


logger = logging.getLogger(__name__)
TOKEN_HASH_PATTERN = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True)
class CampaignValidationResult:
    errors: list[dict[str, str]]
    warnings: list[dict[str, str]]

    @property
    def valid(self) -> bool:
        return not self.errors


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def effective_campaign_status(
    campaign: SurveyCampaign, *, now: datetime | None = None
) -> CampaignStatus:
    current = as_utc(now) or datetime.now(UTC)
    stored = CampaignStatus(campaign.status)
    if stored in {CampaignStatus.CLOSED, CampaignStatus.ARCHIVED, CampaignStatus.PAUSED, CampaignStatus.DRAFT}:
        return stored
    closes_at = as_utc(campaign.closes_at)
    if closes_at is not None and current >= closes_at:
        return CampaignStatus.CLOSED
    if stored == CampaignStatus.SCHEDULED:
        opens_at = as_utc(campaign.opens_at)
        if opens_at is not None and current >= opens_at:
            return CampaignStatus.PUBLISHED
    return stored


def get_campaign(db: Session, campaign_id: int, *, for_update: bool = False) -> SurveyCampaign:
    statement = select(SurveyCampaign).where(SurveyCampaign.id == campaign_id)
    if for_update:
        statement = statement.with_for_update()
    campaign = db.scalar(statement)
    if campaign is None:
        raise SurveyError("campaign_not_found", "Campaign not found.", 404)
    return campaign


def assert_campaign_revision(campaign: SurveyCampaign, expected_revision: int) -> None:
    if campaign.revision != expected_revision:
        raise SurveyError(
            "stale_campaign_revision",
            "This campaign changed in another session. Reload it before continuing.",
            409,
        )


def touch_campaign(campaign: SurveyCampaign) -> None:
    campaign.revision += 1


def _eligible_version(db: Session, version_id: int) -> SurveyVersion:
    version = db.get(SurveyVersion, version_id)
    if version is None:
        raise SurveyError("campaign_version_not_found", "Survey version not found.", 404)
    template = db.get(SurveyTemplate, version.template_id)
    if version.status != VersionStatus.LOCKED.value:
        raise SurveyError(
            "campaign_version_not_locked",
            "New campaigns may use only a locked questionnaire version.",
            422,
        )
    if template is None or template.current_locked_version_id != version.id:
        raise SurveyError(
            "campaign_version_not_current",
            "New campaigns may use only the template's current locked version.",
            422,
        )
    return version


def _next_slug(db: Session, name: str) -> str:
    base = campaign_slug(name)
    candidate = base
    suffix = 2
    while db.scalar(select(SurveyCampaign.id).where(SurveyCampaign.slug == candidate).limit(1)):
        tail = f"-{suffix}"
        candidate = f"{base[:160 - len(tail)].rstrip('-')}{tail}"
        suffix += 1
    return candidate


def _date_range_error(opens_at: datetime | None, closes_at: datetime | None) -> None:
    if opens_at is not None and closes_at is not None and closes_at <= opens_at:
        raise SurveyError(
            "campaign_date_range_invalid",
            "Campaign closing time must be later than its opening time.",
            422,
        )


def list_campaigns(
    db: Session, *, search: str | None = None, status: str | None = None
) -> list[SurveyCampaign]:
    statement = select(SurveyCampaign).order_by(SurveyCampaign.updated_at.desc(), SurveyCampaign.id.desc())
    if search:
        statement = statement.where(func.lower(SurveyCampaign.name).contains(search.strip().lower()))
    if status:
        statement = statement.where(SurveyCampaign.status == status)
    return list(db.scalars(statement).all())


def create_campaign(
    db: Session,
    *,
    name: str,
    description: str | None,
    survey_version_id: int,
    opens_at: datetime | None,
    closes_at: datetime | None,
    admin_id: int,
    actor: AuditActor | None = None,
) -> SurveyCampaign:
    _eligible_version(db, survey_version_id)
    normalized_opens = as_utc(opens_at)
    normalized_closes = as_utc(closes_at)
    _date_range_error(normalized_opens, normalized_closes)
    campaign = SurveyCampaign(
        name=name.strip(),
        description=description.strip() if description else None,
        slug=_next_slug(db, name),
        survey_version_id=survey_version_id,
        status=CampaignStatus.DRAFT.value,
        revision=1,
        opens_at=normalized_opens,
        closes_at=normalized_closes,
        created_by_admin_id=admin_id,
    )
    try:
        db.add(campaign)
        db.flush()
        if actor is not None:
            record_event(
                db,
                actor=actor,
                action="campaign_created",
                entity_type="survey_campaign",
                entity_id=campaign.id,
                entity_label=campaign.name,
                details={"status": campaign.status, "survey_version_id": campaign.survey_version_id},
            )
        db.commit()
        db.refresh(campaign)
    except IntegrityError:
        db.rollback()
        raise SurveyError("campaign_slug_conflict", "A campaign with that public slug already exists.", 409) from None
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("campaign_create_failed", "The campaign could not be created.", 500) from None
    logger.info(
        "campaign_created",
        extra={"campaign_id": campaign.id, "admin_id": admin_id, "version_id": survey_version_id, "outcome": "success"},
    )
    return campaign


def update_campaign(
    db: Session, campaign_id: int, payload, *, admin_id: int, actor: AuditActor | None = None
) -> SurveyCampaign:
    campaign = get_campaign(db, campaign_id, for_update=True)
    assert_campaign_revision(campaign, payload.expected_revision)
    effective = effective_campaign_status(campaign)
    if campaign.status in {CampaignStatus.CLOSED.value, CampaignStatus.ARCHIVED.value} or effective == CampaignStatus.CLOSED:
        raise SurveyError("campaign_read_only", "Closed and archived campaigns cannot be edited.", 409)

    fields = payload.model_fields_set
    if "survey_version_id" in fields:
        if payload.survey_version_id is None:
            raise SurveyError("campaign_version_required", "A campaign requires a survey version.", 422)
        if campaign.published_at is not None or campaign.status != CampaignStatus.DRAFT.value:
            raise SurveyError("campaign_version_frozen", "The questionnaire version is frozen after publication.", 409)
        _eligible_version(db, payload.survey_version_id)
        campaign.survey_version_id = payload.survey_version_id
    if "name" in fields:
        if payload.name is None:
            raise SurveyError("campaign_name_required", "Campaign name cannot be empty.", 422)
        campaign.name = payload.name.strip()
    if "description" in fields:
        campaign.description = payload.description.strip() if payload.description else None
    if "opens_at" in fields:
        if campaign.status not in {CampaignStatus.DRAFT.value, CampaignStatus.SCHEDULED.value} or (
            campaign.status == CampaignStatus.SCHEDULED.value and effective != CampaignStatus.SCHEDULED
        ):
            raise SurveyError("campaign_open_time_frozen", "The opening time can no longer be changed.", 409)
        if campaign.status == CampaignStatus.SCHEDULED.value and payload.opens_at is None:
            raise SurveyError("campaign_dates_required", "Scheduled campaigns require an opening time.", 422)
        campaign.opens_at = as_utc(payload.opens_at)
    if "closes_at" in fields:
        if campaign.published_at is not None and payload.closes_at is None:
            raise SurveyError("campaign_dates_required", "Published campaigns require a closing time.", 422)
        new_close = as_utc(payload.closes_at)
        if campaign.published_at is not None and new_close is not None and new_close <= datetime.now(UTC):
            raise SurveyError("campaign_close_time_elapsed", "Use Close to end an active campaign.", 409)
        campaign.closes_at = new_close

    opens_at = as_utc(campaign.opens_at)
    closes_at = as_utc(campaign.closes_at)
    _date_range_error(opens_at, closes_at)
    touch_campaign(campaign)
    try:
        if actor is not None:
            record_event(
                db,
                actor=actor,
                action="campaign_updated",
                entity_type="survey_campaign",
                entity_id=campaign.id,
                entity_label=campaign.name,
                details={"changed_fields": sorted(fields)},
            )
        db.commit()
        db.refresh(campaign)
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("campaign_update_failed", "The campaign could not be updated.", 500) from None
    logger.info(
        "campaign_updated",
        extra={"campaign_id": campaign.id, "admin_id": admin_id, "outcome": "success"},
    )
    return campaign


def _issue(code: str, path: str, message: str) -> dict[str, str]:
    return {"code": code, "path": path, "message": message}


def _validate_campaign_record(db: Session, campaign: SurveyCampaign) -> CampaignValidationResult:
    errors: list[dict[str, str]] = []
    warnings: list[dict[str, str]] = []
    if campaign.status != CampaignStatus.DRAFT.value or campaign.published_at is not None:
        errors.append(_issue("campaign_status_not_publishable", "status", "Only a pristine draft campaign can be published."))

    version = db.get(SurveyVersion, campaign.survey_version_id)
    template = db.get(SurveyTemplate, version.template_id) if version else None
    if version is None:
        errors.append(_issue("campaign_version_not_found", "survey_version_id", "The selected questionnaire version no longer exists."))
    elif version.status != VersionStatus.LOCKED.value:
        errors.append(_issue("campaign_version_not_locked", "survey_version_id", "Select a locked questionnaire version."))
    elif template is None or template.current_locked_version_id != version.id:
        errors.append(_issue("campaign_version_not_current", "survey_version_id", "Select the template's current locked version."))
    else:
        try:
            content_set = version_content_set(db, version.id)
            definition_validation = validate_content_set(db, content_set.id)
            if not definition_validation.valid or content_hash(db, content_set.id) != version.content_hash:
                errors.append(_issue("campaign_version_invalid", "survey_version_id", "The locked questionnaire snapshot is invalid."))
        except SurveyError:
            errors.append(_issue("campaign_version_invalid", "survey_version_id", "The locked questionnaire snapshot is missing."))

    opens_at = as_utc(campaign.opens_at)
    closes_at = as_utc(campaign.closes_at)
    if opens_at is None:
        errors.append(_issue("campaign_dates_required", "opens_at", "Set an opening time before publishing."))
    if closes_at is None:
        errors.append(_issue("campaign_dates_required", "closes_at", "Set a closing time before publishing."))
    if opens_at is not None and closes_at is not None and closes_at <= opens_at:
        errors.append(_issue("campaign_date_range_invalid", "closes_at", "Closing time must be later than opening time."))
    if closes_at is not None and closes_at <= datetime.now(UTC):
        errors.append(_issue("campaign_already_ended", "closes_at", "Closing time must be in the future."))

    assignments = list(
        db.execute(
            select(CampaignInstitution, Institution).join(
                Institution, Institution.id == CampaignInstitution.institution_id
            ).where(CampaignInstitution.campaign_id == campaign.id)
        ).all()
    )
    if not assignments:
        errors.append(_issue("campaign_has_no_institutions", "institutions", "Select at least one institution before publishing."))
    enabled = [(distribution, institution) for distribution, institution in assignments if distribution.enabled]
    if assignments and not enabled:
        errors.append(_issue("campaign_has_no_enabled_institutions", "institutions", "Enable at least one institution before publishing."))
    if len({distribution.institution_id for distribution, _ in assignments}) != len(assignments):
        errors.append(_issue("campaign_institutions_duplicate", "institutions", "An institution is assigned more than once."))
    for distribution, institution in enabled:
        path = f"institutions.{distribution.id}"
        if not institution.is_active:
            errors.append(_issue("campaign_institution_inactive", path, f"{distribution.institution_name_snapshot} is inactive."))
        if not TOKEN_HASH_PATTERN.fullmatch(distribution.public_token_hash):
            errors.append(_issue("campaign_distribution_token_invalid", f"{path}.link", "Regenerate this institution's public link."))
        if not distribution.public_token_ciphertext:
            errors.append(_issue("campaign_distribution_token_unavailable", f"{path}.link", "Regenerate this institution's public link once so administrators can retrieve it."))
        if not distribution.institution_name_snapshot.strip() or not distribution.institution_domain_snapshot.strip() or not distribution.institution_slug.strip():
            errors.append(_issue("campaign_distribution_snapshot_invalid", path, "The institution snapshot is incomplete."))
    return CampaignValidationResult(errors=errors, warnings=warnings)


def validate_campaign(db: Session, campaign_id: int) -> CampaignValidationResult:
    return _validate_campaign_record(db, get_campaign(db, campaign_id))


def publish_campaign(
    db: Session, campaign_id: int, *, expected_revision: int, admin_id: int,
    actor: AuditActor | None = None,
) -> SurveyCampaign:
    campaign = get_campaign(db, campaign_id, for_update=True)
    assert_campaign_revision(campaign, expected_revision)
    result = _validate_campaign_record(db, campaign)
    if not result.valid:
        logger.warning(
            "campaign_validation_failed",
            extra={"campaign_id": campaign.id, "admin_id": admin_id, "error_count": len(result.errors), "outcome": "rejected"},
        )
        raise SurveyError(
            "campaign_publish_validation_failed",
            "Correct the campaign validation errors before publishing.",
            422,
            result.errors,
        )
    now = datetime.now(UTC)
    previous = campaign.status
    campaign.status = (
        CampaignStatus.SCHEDULED.value
        if as_utc(campaign.opens_at) > now
        else CampaignStatus.PUBLISHED.value
    )
    campaign.published_by_admin_id = admin_id
    campaign.published_at = now
    touch_campaign(campaign)
    if actor is not None:
        record_event(
            db,
            actor=actor,
            action="campaign_published",
            entity_type="survey_campaign",
            entity_id=campaign.id,
            entity_label=campaign.name,
            details={"previous_status": previous, "status": campaign.status},
        )
    db.commit()
    db.refresh(campaign)
    logger.info(
        "campaign_published",
        extra={
            "campaign_id": campaign.id, "admin_id": admin_id, "version_id": campaign.survey_version_id,
            "previous_status": previous, "next_status": campaign.status, "outcome": "success",
        },
    )
    return campaign


def _transition(
    db: Session,
    campaign_id: int,
    *,
    expected_revision: int,
    admin_id: int,
    action: str,
    actor: AuditActor | None = None,
) -> SurveyCampaign:
    campaign = get_campaign(db, campaign_id, for_update=True)
    assert_campaign_revision(campaign, expected_revision)
    previous = campaign.status
    effective = effective_campaign_status(campaign)
    now = datetime.now(UTC)
    if action == "pause":
        if effective != CampaignStatus.PUBLISHED or campaign.status not in {CampaignStatus.SCHEDULED.value, CampaignStatus.PUBLISHED.value}:
            raise SurveyError("campaign_transition_invalid", "Only an open campaign can be paused.", 409)
        campaign.status = CampaignStatus.PAUSED.value
    elif action == "resume":
        if campaign.status != CampaignStatus.PAUSED.value:
            raise SurveyError("campaign_transition_invalid", "Only a paused campaign can be resumed.", 409)
        if as_utc(campaign.closes_at) is None or as_utc(campaign.closes_at) <= now:
            raise SurveyError("campaign_transition_invalid", "This campaign has reached its closing time and cannot be resumed.", 409)
        campaign.status = CampaignStatus.PUBLISHED.value
    elif action == "close":
        if campaign.status not in {CampaignStatus.SCHEDULED.value, CampaignStatus.PUBLISHED.value, CampaignStatus.PAUSED.value}:
            raise SurveyError("campaign_transition_invalid", "Only a scheduled, published, or paused campaign can be closed.", 409)
        campaign.status = CampaignStatus.CLOSED.value
        campaign.closed_at = now
    elif action == "archive":
        if campaign.status != CampaignStatus.CLOSED.value:
            raise SurveyError("campaign_transition_invalid", "Only a closed campaign can be archived.", 409)
        campaign.status = CampaignStatus.ARCHIVED.value
        campaign.archived_at = now
    else:
        raise ValueError(f"Unknown campaign transition: {action}")
    touch_campaign(campaign)
    if actor is not None:
        audit_action = {
            "pause": "campaign_paused",
            "resume": "campaign_resumed",
            "close": "campaign_closed",
            "archive": "campaign_archived",
        }[action]
        record_event(
            db,
            actor=actor,
            action=audit_action,
            entity_type="survey_campaign",
            entity_id=campaign.id,
            entity_label=campaign.name,
            details={"previous_status": previous, "status": campaign.status},
        )
    db.commit()
    db.refresh(campaign)
    logger.info(
        "campaign_status_changed",
        extra={
            "campaign_id": campaign.id, "admin_id": admin_id,
            "previous_status": previous, "next_status": campaign.status, "outcome": "success",
        },
    )
    return campaign


def pause_campaign(db: Session, campaign_id: int, *, expected_revision: int, admin_id: int, actor: AuditActor | None = None) -> SurveyCampaign:
    return _transition(db, campaign_id, expected_revision=expected_revision, admin_id=admin_id, action="pause", actor=actor)


def resume_campaign(db: Session, campaign_id: int, *, expected_revision: int, admin_id: int, actor: AuditActor | None = None) -> SurveyCampaign:
    return _transition(db, campaign_id, expected_revision=expected_revision, admin_id=admin_id, action="resume", actor=actor)


def close_campaign(db: Session, campaign_id: int, *, expected_revision: int, admin_id: int, actor: AuditActor | None = None) -> SurveyCampaign:
    return _transition(db, campaign_id, expected_revision=expected_revision, admin_id=admin_id, action="close", actor=actor)


def archive_campaign(db: Session, campaign_id: int, *, expected_revision: int, admin_id: int, actor: AuditActor | None = None) -> SurveyCampaign:
    return _transition(db, campaign_id, expected_revision=expected_revision, admin_id=admin_id, action="archive", actor=actor)


def delete_campaign(
    db: Session, campaign_id: int, *, expected_revision: int, admin_id: int,
    actor: AuditActor | None = None,
) -> None:
    campaign = get_campaign(db, campaign_id, for_update=True)
    assert_campaign_revision(campaign, expected_revision)
    if campaign.status != CampaignStatus.DRAFT.value or campaign.published_at is not None:
        raise SurveyError("campaign_delete_forbidden", "Only an unpublished draft campaign can be deleted.", 409)
    campaign_name = campaign.name
    db.execute(delete(CampaignInstitution).where(CampaignInstitution.campaign_id == campaign.id))
    db.delete(campaign)
    if actor is not None:
        record_event(
            db,
            actor=actor,
            action="campaign_deleted",
            entity_type="survey_campaign",
            entity_id=campaign_id,
            entity_label=campaign_name,
        )
    db.commit()
    logger.info(
        "campaign_deleted",
        extra={"campaign_id": campaign_id, "admin_id": admin_id, "outcome": "success"},
    )


def _version_summary(db: Session, campaign: SurveyCampaign) -> CampaignVersionSummary:
    version = db.get(SurveyVersion, campaign.survey_version_id)
    if version is None:
        raise SurveyError("campaign_version_not_found", "Campaign questionnaire version not found.", 500)
    return CampaignVersionSummary(
        id=version.id,
        template_id=version.template_id,
        template_name=version.snapshot_name,
        version_label=version.version_label,
        status=version.status,
        locked_at=version.locked_at,
    )


def _distribution_public_url(
    campaign: SurveyCampaign, distribution: CampaignInstitution
) -> str | None:
    if not distribution.public_token_ciphertext:
        return None
    try:
        raw_token = decrypt_public_token(
            distribution.public_token_ciphertext,
            app_secret=settings.app_secret_key,
        )
        if hash_public_token(raw_token) != distribution.public_token_hash:
            raise ValueError("Public token hash mismatch")
        return build_public_url(
            base_url=settings.survey_public_base_url,
            campaign_slug_value=campaign.slug,
            institution_slug_value=distribution.institution_slug,
            raw_token=raw_token,
        )
    except ValueError:
        raise SurveyError(
            "campaign_distribution_token_unreadable",
            "A campaign public link cannot be recovered. Regenerate it before continuing.",
            500,
        ) from None


def distribution_reads(
    db: Session, campaign_id: int, *, include_public_urls: bool = False
) -> list[CampaignInstitutionRead]:
    campaign = get_campaign(db, campaign_id) if include_public_urls else None
    rows = db.execute(
        select(CampaignInstitution, Institution.is_active).join(
            Institution, Institution.id == CampaignInstitution.institution_id
        ).where(CampaignInstitution.campaign_id == campaign_id).order_by(
            CampaignInstitution.institution_name_snapshot, CampaignInstitution.id
        )
    ).all()
    return [
        CampaignInstitutionRead(
            id=item.id,
            campaign_id=item.campaign_id,
            institution_id=item.institution_id,
            institution_name_snapshot=item.institution_name_snapshot,
            institution_domain_snapshot=item.institution_domain_snapshot,
            institution_slug=item.institution_slug,
            token_prefix=item.token_prefix,
            public_url=(
                _distribution_public_url(campaign, item)
                if include_public_urls and campaign is not None
                else None
            ),
            enabled=item.enabled,
            current_institution_active=bool(active),
            token_issued_at=item.token_issued_at,
            created_at=item.created_at,
            updated_at=item.updated_at,
        )
        for item, active in rows
    ]


def campaign_summary(db: Session, campaign: SurveyCampaign) -> CampaignSummary:
    institutions = distribution_reads(db, campaign.id)
    return CampaignSummary(
        id=campaign.id,
        name=campaign.name,
        description=campaign.description,
        slug=campaign.slug,
        survey_version_id=campaign.survey_version_id,
        status=CampaignStatus(campaign.status),
        effective_status=effective_campaign_status(campaign),
        revision=campaign.revision,
        opens_at=campaign.opens_at,
        closes_at=campaign.closes_at,
        published_at=campaign.published_at,
        closed_at=campaign.closed_at,
        archived_at=campaign.archived_at,
        created_at=campaign.created_at,
        updated_at=campaign.updated_at,
        institution_count=len(institutions),
        enabled_institution_count=sum(1 for item in institutions if item.enabled),
        version=_version_summary(db, campaign),
    )


def campaign_read(
    db: Session,
    campaign: SurveyCampaign | int,
    *,
    include_public_urls: bool = False,
) -> CampaignRead:
    record = get_campaign(db, campaign) if isinstance(campaign, int) else campaign
    summary = campaign_summary(db, record)
    return CampaignRead(
        **summary.model_dump(),
        institutions=distribution_reads(
            db, record.id, include_public_urls=include_public_urls
        ),
    )
