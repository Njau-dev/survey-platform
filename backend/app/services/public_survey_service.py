from __future__ import annotations

from dataclasses import dataclass
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import SurveyError
from app.core.survey import CampaignStatus, VersionStatus
from app.models.campaign_institution import CampaignInstitution
from app.models.institution import Institution
from app.models.survey_campaign import SurveyCampaign
from app.models.survey_version import SurveyVersion
from app.schemas.public_survey import PublicSurveyContext
from app.services.campaign_service import effective_campaign_status
from app.utils.tokens import hash_public_token


TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{32,128}$")


@dataclass(frozen=True)
class PublicSurveyResolution:
    distribution: CampaignInstitution
    campaign: SurveyCampaign
    institution: Institution
    version: SurveyVersion


def _unavailable() -> SurveyError:
    return SurveyError("survey_link_unavailable", "This survey link is unavailable.", 404)


def resolve_public_survey(
    db: Session,
    *,
    campaign_slug: str,
    institution_slug: str,
    public_token: str,
) -> PublicSurveyResolution:
    if not TOKEN_PATTERN.fullmatch(public_token):
        raise _unavailable()
    digest = hash_public_token(public_token)
    row = db.execute(
        select(CampaignInstitution, SurveyCampaign, Institution, SurveyVersion)
        .join(SurveyCampaign, SurveyCampaign.id == CampaignInstitution.campaign_id)
        .join(Institution, Institution.id == CampaignInstitution.institution_id)
        .join(SurveyVersion, SurveyVersion.id == SurveyCampaign.survey_version_id)
        .where(CampaignInstitution.public_token_hash == digest)
    ).first()
    if row is None:
        raise _unavailable()
    distribution, campaign, institution, version = row
    if (
        campaign.slug != campaign_slug
        or distribution.institution_slug != institution_slug
        or not distribution.enabled
        or not institution.is_active
        or institution.domain != distribution.institution_domain_snapshot
    ):
        raise _unavailable()

    effective = effective_campaign_status(campaign)
    if effective == CampaignStatus.SCHEDULED:
        raise SurveyError("survey_not_open", "This survey is not open yet.", 409)
    if effective == CampaignStatus.PAUSED:
        raise SurveyError(
            "survey_paused", "This survey is temporarily paused. Please try again later.", 409
        )
    if effective in {CampaignStatus.CLOSED, CampaignStatus.ARCHIVED}:
        raise SurveyError("survey_closed", "This survey is closed.", 410)
    if effective != CampaignStatus.PUBLISHED:
        raise _unavailable()
    if version.status not in {VersionStatus.LOCKED.value, VersionStatus.SUPERSEDED.value}:
        raise _unavailable()
    return PublicSurveyResolution(distribution, campaign, institution, version)


def public_context(resolution: PublicSurveyResolution) -> PublicSurveyContext:
    return PublicSurveyContext(
        state="available",
        campaign_name=resolution.campaign.name,
        campaign_description=resolution.campaign.description,
        institution_name=resolution.distribution.institution_name_snapshot,
        questionnaire_name=resolution.version.snapshot_name,
        questionnaire_description=resolution.version.snapshot_description,
        version_label=resolution.version.version_label,
        opens_at=resolution.campaign.opens_at,
        closes_at=resolution.campaign.closes_at,
    )
