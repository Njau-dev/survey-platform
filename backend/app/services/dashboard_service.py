from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import SurveyError
from app.models.admin_user import AdminUser
from app.models.audit_log import AuditLog
from app.models.campaign_institution import CampaignInstitution
from app.models.institution import Institution
from app.models.submitted_response import SubmittedResponse
from app.models.survey_campaign import SurveyCampaign
from app.models.survey_template import SurveyTemplate
from app.models.survey_version import SurveyVersion
from app.services.analytics_service import (
    AnalyticsFilters,
    NAIROBI,
    REPORTING_TIMEZONE,
    _as_utc,
    _local_boundary,
    breakdown,
    overview,
    suppress_buckets,
)
from app.services.campaign_service import effective_campaign_status


def _campaign_payload(
    campaign: SurveyCampaign,
    *,
    version: SurveyVersion | None,
    institution_count: int,
    response_count: int,
) -> dict[str, object]:
    return {
        "id": campaign.id,
        "name": campaign.name,
        "status": campaign.status,
        "effective_status": effective_campaign_status(campaign).value,
        "survey_version_id": campaign.survey_version_id,
        "version_label": version.version_label if version else None,
        "institution_count": institution_count,
        "response_count": response_count,
        "opens_at": campaign.opens_at,
        "closes_at": campaign.closes_at,
        "updated_at": campaign.updated_at,
    }


def _selected_campaign(campaigns: list[SurveyCampaign], campaign_id: int | None) -> SurveyCampaign | None:
    if campaign_id is not None:
        selected = next((item for item in campaigns if item.id == campaign_id), None)
        if selected is None:
            raise SurveyError("dashboard_campaign_not_found", "Campaign not found.", 404)
        return selected
    published = [item for item in campaigns if effective_campaign_status(item).value == "published"]
    if published:
        return max(published, key=lambda item: (item.published_at or item.updated_at, item.id))
    paused = [item for item in campaigns if effective_campaign_status(item).value == "paused"]
    return max(paused, key=lambda item: (item.updated_at, item.id)) if paused else None


def _response_activity(db: Session) -> tuple[list[dict[str, object]], bool]:
    today = datetime.now(NAIROBI).date()
    start = today - timedelta(days=29)
    submitted_at = db.scalars(
        select(SubmittedResponse.submitted_at).where(SubmittedResponse.submitted_at >= _local_boundary(start))
    ).all()
    counts = Counter(
        _as_utc(value).astimezone(NAIROBI).date().isoformat()
        for value in submitted_at
    )
    source = [
        {"date": (start + timedelta(days=offset)).isoformat(), "_count": counts[(start + timedelta(days=offset)).isoformat()]}
        for offset in range(30)
    ]
    return suppress_buckets(source)


def dashboard_data(db: Session, *, campaign_id: int | None = None) -> dict[str, object]:
    institutions = list(db.scalars(select(Institution)).all())
    templates = list(db.scalars(select(SurveyTemplate)).all())
    versions = list(db.scalars(select(SurveyVersion)).all())
    campaigns = list(db.scalars(select(SurveyCampaign).order_by(SurveyCampaign.updated_at.desc(), SurveyCampaign.id.desc())).all())
    admins = list(db.scalars(select(AdminUser)).all())

    institution_counts = dict(
        db.execute(select(CampaignInstitution.campaign_id, func.count(CampaignInstitution.id)).group_by(CampaignInstitution.campaign_id)).all()
    )
    response_counts = dict(
        db.execute(select(SubmittedResponse.campaign_id, func.count(SubmittedResponse.id)).group_by(SubmittedResponse.campaign_id)).all()
    )
    version_by_id = {item.id: item for item in versions}
    selected = _selected_campaign(campaigns, campaign_id)
    lifecycle = Counter(effective_campaign_status(item).value for item in campaigns)
    activity, hidden_days_present = _response_activity(db)

    selected_analytics: dict[str, object] | None = None
    institution_activity: list[dict[str, object]] | None = None
    role_distribution: list[dict[str, object]] | None = None
    if selected is not None:
        selected_analytics = overview(db, selected.id, AnalyticsFilters())
        institution_breakdown = breakdown(db, selected.id, "institution", AnalyticsFilters())
        role_breakdown = breakdown(db, selected.id, "role", AnalyticsFilters())
        raw_institutions = institution_breakdown.get("buckets")
        raw_roles = role_breakdown.get("buckets")
        if isinstance(raw_institutions, list):
            institution_activity = sorted(
                raw_institutions,
                key=lambda item: int(item.get("count") or -1) if isinstance(item, dict) else -1,
                reverse=True,
            )[:5]
        if isinstance(raw_roles, list):
            role_distribution = [item for item in raw_roles if isinstance(item, dict) and item.get("count") not in {None, 0}]

    recent_campaigns = [
        _campaign_payload(
            item,
            version=version_by_id.get(item.survey_version_id),
            institution_count=int(institution_counts.get(item.id, 0)),
            response_count=int(response_counts.get(item.id, 0)),
        )
        for item in campaigns[:5]
    ]
    recent_audit = list(
        db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(8)).all()
    )
    last_sync = db.scalar(select(func.max(Institution.last_synced_at)))
    selected_payload = (
        _campaign_payload(
            selected,
            version=version_by_id.get(selected.survey_version_id),
            institution_count=int(institution_counts.get(selected.id, 0)),
            response_count=int(response_counts.get(selected.id, 0)),
        )
        if selected else None
    )
    return {
        "generated_at": datetime.now(NAIROBI),
        "reporting_timezone": REPORTING_TIMEZONE,
        "analytics_min_group_size": settings.analytics_min_group_size,
        "summary": {
            "institutions": {"total": len(institutions), "active": sum(item.is_active for item in institutions), "inactive": sum(not item.is_active for item in institutions)},
            "templates": len(templates),
            "versions": {"locked": sum(item.status == "locked" for item in versions), "superseded": sum(item.status == "superseded" for item in versions)},
            "campaigns": len(campaigns),
            "submitted_responses": int(sum(response_counts.values())),
            "administrators": {"total": len(admins), "active": sum(item.is_active for item in admins)},
        },
        "campaign_lifecycle": {key: lifecycle.get(key, 0) for key in ("draft", "scheduled", "published", "paused", "closed", "archived")},
        "response_activity": activity,
        "hidden_days_present": hidden_days_present,
        "campaigns": [
            _campaign_payload(item, version=version_by_id.get(item.survey_version_id), institution_count=int(institution_counts.get(item.id, 0)), response_count=int(response_counts.get(item.id, 0)))
            for item in campaigns
        ],
        "selected_campaign": selected_payload,
        "selected_campaign_analytics": selected_analytics,
        "institution_activity": institution_activity,
        "role_distribution": role_distribution,
        "recent_campaigns": recent_campaigns,
        "recent_audit_activity": [
            {
                "id": item.id, "action": item.action, "actor_name": item.actor_name_snapshot,
                "entity_label": item.entity_label, "created_at": item.created_at,
            }
            for item in recent_audit
        ],
        "institution_sync": {"last_synced_at": last_sync},
    }
