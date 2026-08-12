from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.core.survey import SurveyRole
from app.db.session import get_db
from app.schemas.analytics import AnalyticsResponse
from app.services.analytics_service import (
    AnalyticsFilters,
    breakdown,
    comments,
    overview,
    question_detail,
    question_list,
)


router = APIRouter(
    prefix="/campaigns/{campaign_id}/analytics",
    tags=["admin campaign analytics"],
    dependencies=[Depends(get_current_admin_user)],
)


def _filters(
    campaign_institution_id: int | None = Query(default=None, gt=0),
    role: SurveyRole | None = None,
    department_external_id: int | None = Query(default=None, gt=0),
    department_unknown: bool = False,
    date_from: date | None = None,
    date_to: date | None = None,
) -> AnalyticsFilters:
    return AnalyticsFilters(
        campaign_institution_id=campaign_institution_id,
        role=role.value if role else None,
        department_external_id=department_external_id,
        department_unknown=department_unknown,
        date_from=date_from,
        date_to=date_to,
    )


def _response(data: dict[str, object], request: Request, response: Response) -> AnalyticsResponse:
    response.headers["Cache-Control"] = "no-store"
    return AnalyticsResponse(data=data, request_id=request.state.request_id)


@router.get("/overview", response_model=AnalyticsResponse)
def analytics_overview(
    campaign_id: int,
    request: Request,
    response: Response,
    filters: AnalyticsFilters = Depends(_filters),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    return _response(overview(db, campaign_id, filters), request, response)


@router.get("/breakdowns/{dimension}", response_model=AnalyticsResponse)
def analytics_breakdown(
    campaign_id: int,
    dimension: Literal["institution", "role", "department"],
    request: Request,
    response: Response,
    filters: AnalyticsFilters = Depends(_filters),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    return _response(breakdown(db, campaign_id, dimension, filters), request, response)


@router.get("/questions", response_model=AnalyticsResponse)
def analytics_questions(
    campaign_id: int,
    request: Request,
    response: Response,
    section_id: int | None = Query(default=None, gt=0),
    group: Literal["technical", "support", "training"] | None = None,
    filters: AnalyticsFilters = Depends(_filters),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    return _response(
        question_list(db, campaign_id, filters, section_id=section_id, group=group),
        request,
        response,
    )


@router.get("/questions/{question_code}", response_model=AnalyticsResponse)
def analytics_question_detail(
    campaign_id: int,
    question_code: str,
    request: Request,
    response: Response,
    filters: AnalyticsFilters = Depends(_filters),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    return _response(question_detail(db, campaign_id, question_code, filters), request, response)


@router.get("/comments", response_model=AnalyticsResponse)
def analytics_comments(
    campaign_id: int,
    request: Request,
    response: Response,
    question_code: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    order: Literal["newest", "oldest"] = "newest",
    filters: AnalyticsFilters = Depends(_filters),
    db: Session = Depends(get_db),
) -> AnalyticsResponse:
    return _response(
        comments(
            db,
            campaign_id,
            filters,
            question_code=question_code,
            page=page,
            page_size=page_size,
            order=order,
        ),
        request,
        response,
    )
