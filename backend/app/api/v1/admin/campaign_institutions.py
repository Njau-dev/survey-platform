from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.campaign_institution import (
    CampaignInstitutionSet,
    CampaignInstitutionUpdate,
    IssuedLinkData,
    IssuedLinkResponse,
    LinkRegenerateRequest,
)
from app.schemas.survey_campaign import (
    CampaignIssuedLinksResponse,
    CampaignResponse,
    CampaignWithIssuedLinks,
)
from app.services.campaign_institution_service import (
    regenerate_distribution_link,
    replace_campaign_institutions,
    set_distribution_enabled,
)
from app.services.campaign_service import campaign_read
from app.services.audit_service import audit_actor


router = APIRouter(
    prefix="/campaigns",
    tags=["admin campaign institutions"],
    dependencies=[Depends(get_current_admin_user)],
)


@router.get("/{campaign_id}/institutions", response_model=CampaignResponse)
def campaign_institutions(
    campaign_id: int,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    return CampaignResponse(
        data=campaign_read(db, campaign_id, include_public_urls=True),
        request_id=request.state.request_id,
    )


@router.put("/{campaign_id}/institutions", response_model=CampaignIssuedLinksResponse)
def campaign_institutions_replace(
    campaign_id: int,
    payload: CampaignInstitutionSet,
    request: Request,
    response: Response,
    admin: AdminUser = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    result = replace_campaign_institutions(
        db,
        campaign_id,
        institution_ids=payload.institution_ids,
        expected_revision=payload.expected_revision,
        admin_id=admin.id,
        actor=audit_actor(admin, request.state.request_id),
    )
    response.headers["Cache-Control"] = "no-store"
    return CampaignIssuedLinksResponse(
        data=CampaignWithIssuedLinks(
            campaign=campaign_read(
                db, result.campaign.id, include_public_urls=True
            ),
            issued_links=result.issued_links,
        ),
        request_id=request.state.request_id,
    )


@router.patch("/{campaign_id}/institutions/{distribution_id}", response_model=CampaignResponse)
def campaign_institution_patch(
    campaign_id: int,
    distribution_id: int,
    payload: CampaignInstitutionUpdate,
    request: Request,
    response: Response,
    admin: AdminUser = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    campaign, _ = set_distribution_enabled(
        db,
        campaign_id,
        distribution_id,
        enabled=payload.enabled,
        expected_revision=payload.expected_revision,
        admin_id=admin.id,
        actor=audit_actor(admin, request.state.request_id),
    )
    response.headers["Cache-Control"] = "no-store"
    return CampaignResponse(
        data=campaign_read(db, campaign.id, include_public_urls=True),
        request_id=request.state.request_id,
    )


@router.post("/{campaign_id}/institutions/{distribution_id}/regenerate-link", response_model=IssuedLinkResponse)
def campaign_institution_regenerate(
    campaign_id: int,
    distribution_id: int,
    payload: LinkRegenerateRequest,
    request: Request,
    response: Response,
    admin: AdminUser = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    result = regenerate_distribution_link(
        db,
        campaign_id,
        distribution_id,
        expected_revision=payload.expected_revision,
        admin_id=admin.id,
        actor=audit_actor(admin, request.state.request_id),
    )
    current = next(
        item
        for item in campaign_read(
            db, result.campaign.id, include_public_urls=True
        ).institutions
        if item.id == distribution_id
    )
    response.headers["Cache-Control"] = "no-store"
    return IssuedLinkResponse(
        data=IssuedLinkData(
            campaign_revision=result.campaign.revision,
            distribution=current,
            issued_link=result.issued_link,
        ),
        request_id=request.state.request_id,
    )
