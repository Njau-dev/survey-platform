from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user, require_admin_mutation_origin
from app.core.exceptions import SurveyError
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.audit_log import (
    AuditClearData,
    AuditClearRequest,
    AuditClearResponse,
    AuditLogListData,
    AuditLogListResponse,
    AuditLogRead,
    AuditLogResponse,
)
from app.services.audit_service import audit_actor, clear_audit_logs, get_audit_log, list_audit_logs


router = APIRouter(prefix="/audit-logs", tags=["admin audit logs"], dependencies=[Depends(get_current_admin_user)])


@router.get("", response_model=AuditLogListResponse)
def audit_index(
    request: Request,
    actor_id: int | None = Query(default=None, ge=1),
    action: str | None = None,
    entity_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> AuditLogListResponse:
    if date_from and date_to and date_from > date_to:
        raise SurveyError("audit_date_range_invalid", "date_from must not be later than date_to.", 422)
    records, total = list_audit_logs(
        db, page=page, page_size=page_size, actor_id=actor_id, action=action,
        entity_type=entity_type, date_from=date_from, date_to=date_to, search=search,
    )
    return AuditLogListResponse(
        data=AuditLogListData(items=[AuditLogRead.model_validate(item) for item in records], total=total, page=page, page_size=page_size),
        request_id=request.state.request_id,
    )


@router.get("/{event_id}", response_model=AuditLogResponse)
def audit_detail(event_id: int, request: Request, db: Session = Depends(get_db)) -> AuditLogResponse:
    return AuditLogResponse(data=AuditLogRead.model_validate(get_audit_log(db, event_id)), request_id=request.state.request_id)


@router.post("/clear", response_model=AuditClearResponse)
def audit_clear(
    payload: AuditClearRequest,
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    _: None = Depends(require_admin_mutation_origin),
    db: Session = Depends(get_db),
) -> AuditClearResponse:
    if payload.confirmation != "CLEAR AUDIT LOGS":
        raise SurveyError("audit_clear_confirmation_invalid", "Enter CLEAR AUDIT LOGS to clear audit history.", 422)
    event = clear_audit_logs(db, actor=audit_actor(admin, request.state.request_id))
    return AuditClearResponse(data=AuditClearData(event=AuditLogRead.model_validate(event)), request_id=request.state.request_id)
