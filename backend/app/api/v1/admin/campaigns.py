from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.core.survey import CampaignStatus
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.survey_campaign import (
    CampaignCreate,
    CampaignListResponse,
    CampaignMutation,
    CampaignResponse,
    CampaignSummary,
    CampaignUpdate,
    CampaignValidationData,
    CampaignValidationIssue,
    CampaignValidationResponse,
)
from app.services.campaign_service import (
    archive_campaign,
    campaign_read,
    campaign_summary,
    close_campaign,
    create_campaign,
    delete_campaign,
    get_campaign,
    list_campaigns,
    pause_campaign,
    publish_campaign,
    resume_campaign,
    update_campaign,
    validate_campaign,
)
from app.services.audit_service import audit_actor


router = APIRouter(
    prefix="/campaigns",
    tags=["admin campaigns"],
    dependencies=[Depends(get_current_admin_user)],
)


def _response(db: Session, campaign_id: int, request: Request) -> CampaignResponse:
    return CampaignResponse(data=campaign_read(db, campaign_id), request_id=request.state.request_id)


@router.get("", response_model=CampaignListResponse)
def campaign_index(
    request: Request,
    search: str | None = None,
    status_filter: CampaignStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
):
    records = list_campaigns(db, search=search, status=status_filter.value if status_filter else None)
    return CampaignListResponse(
        data=[campaign_summary(db, item) for item in records],
        request_id=request.state.request_id,
    )


@router.post("", response_model=CampaignResponse, status_code=status.HTTP_201_CREATED)
def campaign_create(
    payload: CampaignCreate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    campaign = create_campaign(
        db,
        name=payload.name,
        description=payload.description,
        survey_version_id=payload.survey_version_id,
        opens_at=payload.opens_at,
        closes_at=payload.closes_at,
        admin_id=admin.id,
        actor=audit_actor(admin, request.state.request_id),
    )
    return _response(db, campaign.id, request)


@router.get("/{campaign_id}", response_model=CampaignResponse)
def campaign_detail(campaign_id: int, request: Request, db: Session = Depends(get_db)):
    return _response(db, campaign_id, request)


@router.patch("/{campaign_id}", response_model=CampaignResponse)
def campaign_patch(
    campaign_id: int,
    payload: CampaignUpdate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    campaign = update_campaign(
        db, campaign_id, payload, admin_id=admin.id,
        actor=audit_actor(admin, request.state.request_id),
    )
    return _response(db, campaign.id, request)


@router.delete("/{campaign_id}", status_code=status.HTTP_204_NO_CONTENT)
def campaign_delete(
    campaign_id: int,
    expected_revision: int,
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
):
    delete_campaign(
        db, campaign_id, expected_revision=expected_revision, admin_id=admin.id,
        actor=audit_actor(admin, request.state.request_id),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{campaign_id}/validate", response_model=CampaignValidationResponse)
def campaign_validate(campaign_id: int, request: Request, db: Session = Depends(get_db)):
    result = validate_campaign(db, campaign_id)
    return CampaignValidationResponse(
        data=CampaignValidationData(
            valid=result.valid,
            errors=[CampaignValidationIssue(**item) for item in result.errors],
            warnings=[CampaignValidationIssue(**item) for item in result.warnings],
        ),
        request_id=request.state.request_id,
    )


def _transition_response(
    action,
    campaign_id: int,
    payload: CampaignMutation,
    request: Request,
    admin: AdminUser,
    db: Session,
) -> CampaignResponse:
    campaign = action(
        db,
        campaign_id,
        expected_revision=payload.expected_revision,
        admin_id=admin.id,
        actor=audit_actor(admin, request.state.request_id),
    )
    return _response(db, campaign.id, request)


@router.post("/{campaign_id}/publish", response_model=CampaignResponse)
def campaign_publish(campaign_id: int, payload: CampaignMutation, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    return _transition_response(publish_campaign, campaign_id, payload, request, admin, db)


@router.post("/{campaign_id}/pause", response_model=CampaignResponse)
def campaign_pause(campaign_id: int, payload: CampaignMutation, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    return _transition_response(pause_campaign, campaign_id, payload, request, admin, db)


@router.post("/{campaign_id}/resume", response_model=CampaignResponse)
def campaign_resume(campaign_id: int, payload: CampaignMutation, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    return _transition_response(resume_campaign, campaign_id, payload, request, admin, db)


@router.post("/{campaign_id}/close", response_model=CampaignResponse)
def campaign_close(campaign_id: int, payload: CampaignMutation, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    return _transition_response(close_campaign, campaign_id, payload, request, admin, db)


@router.post("/{campaign_id}/archive", response_model=CampaignResponse)
def campaign_archive(campaign_id: int, payload: CampaignMutation, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    return _transition_response(archive_campaign, campaign_id, payload, request, admin, db)
