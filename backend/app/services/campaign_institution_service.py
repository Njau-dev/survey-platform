from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import hashlib
import logging

from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import SurveyError
from app.core.survey import CampaignStatus
from app.models.campaign_institution import CampaignInstitution
from app.models.institution import Institution
from app.models.survey_campaign import SurveyCampaign
from app.schemas.campaign_institution import IssuedLink
from app.services.campaign_service import (
    assert_campaign_revision,
    effective_campaign_status,
    get_campaign,
    touch_campaign,
)
from app.services.audit_service import AuditActor, record_event
from app.utils.tokens import (
    build_public_url,
    encrypt_public_token,
    generate_public_token,
    hash_public_token,
    institution_slug,
    token_prefix,
)


logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class InstitutionSetResult:
    campaign: SurveyCampaign
    issued_links: list[IssuedLink]


@dataclass(frozen=True)
class RegeneratedLinkResult:
    campaign: SurveyCampaign
    distribution: CampaignInstitution
    issued_link: IssuedLink


def _new_token(db: Session) -> tuple[str, str]:
    for _ in range(5):
        raw = generate_public_token()
        digest = hash_public_token(raw)
        if db.scalar(select(CampaignInstitution.id).where(CampaignInstitution.public_token_hash == digest).limit(1)) is None:
            return raw, digest
    raise SurveyError("public_link_generation_failed", "A unique public link could not be generated.", 500)


def _public_url(campaign: SurveyCampaign, distribution: CampaignInstitution, raw_token: str) -> str:
    try:
        return build_public_url(
            base_url=settings.survey_public_base_url,
            campaign_slug_value=campaign.slug,
            institution_slug_value=distribution.institution_slug,
            raw_token=raw_token,
        )
    except ValueError:
        raise SurveyError("public_link_not_configured", "The survey public base URL is not configured correctly.", 500) from None


def _unique_institution_slug(domain: str, used: set[str]) -> str:
    base = institution_slug(domain)
    if base not in used:
        return base
    suffix = hashlib.sha256(domain.encode("utf-8")).hexdigest()[:6]
    candidate = f"{base[:93].rstrip('-')}-{suffix}"
    counter = 2
    while candidate in used:
        tail = f"-{counter}"
        candidate = f"{base[:100-len(tail)].rstrip('-')}{tail}"
        counter += 1
    return candidate


def replace_campaign_institutions(
    db: Session,
    campaign_id: int,
    *,
    institution_ids: list[int],
    expected_revision: int,
    admin_id: int,
    actor: AuditActor | None = None,
) -> InstitutionSetResult:
    campaign = get_campaign(db, campaign_id, for_update=True)
    assert_campaign_revision(campaign, expected_revision)
    if campaign.status != CampaignStatus.DRAFT.value or campaign.published_at is not None:
        raise SurveyError("campaign_membership_frozen", "Institution membership is frozen after publication.", 409)
    if len(institution_ids) != len(set(institution_ids)):
        raise SurveyError("campaign_institutions_duplicate", "Institution IDs must be unique.", 422)

    desired_ids = set(institution_ids)
    institutions = list(
        db.scalars(select(Institution).where(Institution.id.in_(desired_ids)).with_for_update()).all()
    ) if desired_ids else []
    found_ids = {item.id for item in institutions}
    if found_ids != desired_ids:
        raise SurveyError("campaign_institution_not_found", "One or more selected institutions do not exist.", 404)
    inactive = [item.name for item in institutions if not item.is_active]
    if inactive:
        raise SurveyError("campaign_institution_inactive", "Only active institutions can be assigned to a campaign.", 422)

    existing = list(
        db.scalars(
            select(CampaignInstitution).where(CampaignInstitution.campaign_id == campaign.id).with_for_update()
        ).all()
    )
    existing_by_institution = {item.institution_id: item for item in existing}
    removed = [item for item in existing if item.institution_id not in desired_ids]
    for item in removed:
        db.delete(item)

    used_slugs = {item.institution_slug for item in existing if item.institution_id in desired_ids}
    issued_links: list[IssuedLink] = []
    now = datetime.now(UTC)
    for institution in sorted(institutions, key=lambda item: (item.name.lower(), item.id)):
        if institution.id in existing_by_institution:
            continue
        raw_token, digest = _new_token(db)
        slug = _unique_institution_slug(institution.domain, used_slugs)
        used_slugs.add(slug)
        distribution = CampaignInstitution(
            campaign_id=campaign.id,
            institution_id=institution.id,
            institution_name_snapshot=institution.name,
            institution_domain_snapshot=institution.domain,
            institution_slug=slug,
            public_token_hash=digest,
            public_token_ciphertext=encrypt_public_token(
                raw_token, app_secret=settings.app_secret_key
            ),
            token_prefix=token_prefix(raw_token),
            enabled=True,
            assigned_by_admin_id=admin_id,
            token_issued_by_admin_id=admin_id,
            token_issued_at=now,
        )
        db.add(distribution)
        db.flush()
        issued_links.append(
            IssuedLink(
                campaign_institution_id=distribution.id,
                institution_name=distribution.institution_name_snapshot,
                token_prefix=distribution.token_prefix,
                public_url=_public_url(campaign, distribution, raw_token),
            )
        )
    touch_campaign(campaign)
    try:
        if actor is not None:
            record_event(
                db, actor=actor, action="campaign_institutions_changed", entity_type="survey_campaign",
                entity_id=campaign.id, entity_label=campaign.name,
                details={"added_count": len(issued_links), "removed_count": len(removed)},
            )
        db.commit()
        db.refresh(campaign)
    except IntegrityError:
        db.rollback()
        raise SurveyError("campaign_institution_conflict", "The institution selection conflicts with an existing distribution.", 409) from None
    except SQLAlchemyError:
        db.rollback()
        raise SurveyError("campaign_institutions_update_failed", "Campaign institutions could not be updated.", 500) from None
    logger.info(
        "campaign_institutions_changed",
        extra={
            "campaign_id": campaign.id, "admin_id": admin_id,
            "added_count": len(issued_links), "removed_count": len(removed), "outcome": "success",
        },
    )
    return InstitutionSetResult(campaign=campaign, issued_links=issued_links)


def _get_distribution(
    db: Session, campaign_id: int, distribution_id: int, *, for_update: bool = False
) -> CampaignInstitution:
    statement = select(CampaignInstitution).where(
        CampaignInstitution.id == distribution_id,
        CampaignInstitution.campaign_id == campaign_id,
    )
    if for_update:
        statement = statement.with_for_update()
    distribution = db.scalar(statement)
    if distribution is None:
        raise SurveyError("campaign_institution_not_found", "Campaign institution not found.", 404)
    return distribution


def _assert_distribution_mutable(campaign: SurveyCampaign) -> None:
    if campaign.status not in {
        CampaignStatus.DRAFT.value,
        CampaignStatus.SCHEDULED.value,
        CampaignStatus.PUBLISHED.value,
        CampaignStatus.PAUSED.value,
    } or effective_campaign_status(campaign) == CampaignStatus.CLOSED:
        raise SurveyError("campaign_distribution_read_only", "Closed and archived campaign links cannot be changed.", 409)


def set_distribution_enabled(
    db: Session,
    campaign_id: int,
    distribution_id: int,
    *,
    enabled: bool,
    expected_revision: int,
    admin_id: int,
    actor: AuditActor | None = None,
) -> tuple[SurveyCampaign, CampaignInstitution]:
    campaign = get_campaign(db, campaign_id, for_update=True)
    assert_campaign_revision(campaign, expected_revision)
    _assert_distribution_mutable(campaign)
    distribution = _get_distribution(db, campaign_id, distribution_id, for_update=True)
    if enabled:
        institution = db.get(Institution, distribution.institution_id)
        if institution is None or not institution.is_active:
            raise SurveyError("campaign_institution_inactive", "An inactive institution distribution cannot be enabled.", 409)
    distribution.enabled = enabled
    touch_campaign(campaign)
    if actor is not None:
        record_event(
            db,
            actor=actor,
            action="campaign_distribution_enabled" if enabled else "campaign_distribution_disabled",
            entity_type="campaign_institution",
            entity_id=distribution.id,
            entity_label=distribution.institution_name_snapshot,
            details={"institution_id": distribution.institution_id},
        )
    db.commit()
    db.refresh(campaign)
    db.refresh(distribution)
    logger.info(
        "campaign_distribution_enabled" if enabled else "campaign_distribution_disabled",
        extra={
            "campaign_id": campaign.id, "campaign_institution_id": distribution.id,
            "admin_id": admin_id, "outcome": "success",
        },
    )
    return campaign, distribution


def regenerate_distribution_link(
    db: Session,
    campaign_id: int,
    distribution_id: int,
    *,
    expected_revision: int,
    admin_id: int,
    actor: AuditActor | None = None,
) -> RegeneratedLinkResult:
    campaign = get_campaign(db, campaign_id, for_update=True)
    assert_campaign_revision(campaign, expected_revision)
    _assert_distribution_mutable(campaign)
    distribution = _get_distribution(db, campaign_id, distribution_id, for_update=True)
    raw_token, digest = _new_token(db)
    distribution.public_token_hash = digest
    distribution.public_token_ciphertext = encrypt_public_token(
        raw_token, app_secret=settings.app_secret_key
    )
    distribution.token_prefix = token_prefix(raw_token)
    distribution.token_issued_by_admin_id = admin_id
    distribution.token_issued_at = datetime.now(UTC)
    public_url = _public_url(campaign, distribution, raw_token)
    touch_campaign(campaign)
    if actor is not None:
        record_event(
            db,
            actor=actor,
            action="campaign_link_regenerated",
            entity_type="campaign_institution",
            entity_id=distribution.id,
            entity_label=distribution.institution_name_snapshot,
            details={"institution_id": distribution.institution_id},
        )
    db.commit()
    db.refresh(campaign)
    db.refresh(distribution)
    issued = IssuedLink(
        campaign_institution_id=distribution.id,
        institution_name=distribution.institution_name_snapshot,
        token_prefix=distribution.token_prefix,
        public_url=public_url,
    )
    logger.info(
        "campaign_link_regenerated",
        extra={
            "campaign_id": campaign.id, "campaign_institution_id": distribution.id,
            "admin_id": admin_id, "outcome": "success",
        },
    )
    return RegeneratedLinkResult(campaign=campaign, distribution=distribution, issued_link=issued)
