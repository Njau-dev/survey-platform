from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.core.survey import VersionStatus
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.survey_version import VersionListResponse, VersionRead, VersionResponse, VersionSummary
from app.services.version_service import approve_and_lock, delete_version, list_versions, read_version
from app.services.audit_service import audit_actor


router = APIRouter(prefix="/survey-versions", tags=["admin survey versions"], dependencies=[Depends(get_current_admin_user)])


def _response(db: Session, version_id: int, request: Request) -> VersionResponse:
    version, definition = read_version(db, version_id)
    return VersionResponse(data=VersionRead(**VersionSummary.model_validate(version).model_dump(), definition=definition), request_id=request.state.request_id)


@router.get("", response_model=VersionListResponse)
def version_index(request: Request, template_id: int | None = None, status_filter: VersionStatus | None = Query(default=None, alias="status"), selectable_only: bool = False, db: Session = Depends(get_db)):
    records = list_versions(
        db,
        template_id=template_id,
        status=status_filter.value if status_filter else None,
        selectable_only=selectable_only,
    )
    return VersionListResponse(data=[VersionSummary.model_validate(item) for item in records], request_id=request.state.request_id)


@router.get("/{version_id}", response_model=VersionResponse)
def version_detail(version_id: int, request: Request, db: Session = Depends(get_db)):
    return _response(db, version_id, request)


@router.delete("/{version_id}", status_code=status.HTTP_204_NO_CONTENT)
def version_delete(version_id: int, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    delete_version(db, version_id, actor=audit_actor(admin, request.state.request_id))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{version_id}/approve-and-lock", response_model=VersionResponse)
def version_lock(version_id: int, request: Request, admin: AdminUser = Depends(get_current_admin_user), db: Session = Depends(get_db)):
    approve_and_lock(db, version_id, admin_id=admin.id, actor=audit_actor(admin, request.state.request_id))
    return _response(db, version_id, request)
