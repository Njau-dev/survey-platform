from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.db.session import get_db
from app.schemas.dashboard import DashboardResponse
from app.services.dashboard_service import dashboard_data


router = APIRouter(prefix="/dashboard", tags=["admin dashboard"], dependencies=[Depends(get_current_admin_user)])


@router.get("", response_model=DashboardResponse)
def dashboard(
    request: Request,
    campaign_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
) -> DashboardResponse:
    return DashboardResponse(data=dashboard_data(db, campaign_id=campaign_id), request_id=request.state.request_id)
