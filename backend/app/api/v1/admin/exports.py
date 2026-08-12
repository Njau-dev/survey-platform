from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.services.export_service import build_response_csv
from app.services.audit_service import audit_actor


router = APIRouter(
    prefix="/campaigns/{campaign_id}/exports",
    tags=["admin campaign exports"],
    dependencies=[Depends(get_current_admin_user)],
)


@router.get("/responses.csv")
def responses_csv(
    campaign_id: int,
    request: Request,
    include_free_text: bool = False,
    admin: AdminUser = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    filename, content = build_response_csv(
        db, campaign_id, include_free_text=include_free_text,
        actor=audit_actor(admin, request.state.request_id),
    )
    return StreamingResponse(
        content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
