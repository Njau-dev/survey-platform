from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user, get_tvet_prime_client
from app.core.config import settings
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.integrations.tvet_prime_client import TvetPrimeClient
from app.schemas.department import DepartmentListData, DepartmentListResponse, DepartmentRead
from app.schemas.institution import (
    InstitutionDetailResponse,
    InstitutionListResponse,
    InstitutionRead,
    InstitutionSyncData,
    InstitutionSyncResponse,
)
from app.services.institution_sync_service import (
    DepartmentCacheResult,
    get_departments,
    get_institution,
    list_institutions,
    sync_institutions,
)
from app.services.audit_service import audit_actor


router = APIRouter(
    prefix="/institutions",
    tags=["admin institutions"],
    dependencies=[Depends(get_current_admin_user)],
)


@router.post("/sync", response_model=InstitutionSyncResponse)
def synchronize_institutions(
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
    client: TvetPrimeClient = Depends(get_tvet_prime_client),
) -> InstitutionSyncResponse:
    result = sync_institutions(
        db, client, request_id=request.state.request_id,
        actor=audit_actor(admin, request.state.request_id),
    )
    return InstitutionSyncResponse(
        data=InstitutionSyncData(
            created=result.created,
            updated=result.updated,
            activated=result.activated,
            deactivated=result.deactivated,
            synchronized_at=result.synchronized_at,
        ),
        request_id=request.state.request_id,
    )


@router.get("", response_model=InstitutionListResponse)
def institutions_index(
    request: Request,
    include_inactive: bool = Query(default=True),
    db: Session = Depends(get_db),
) -> InstitutionListResponse:
    institutions = list_institutions(db, include_inactive=include_inactive)
    return InstitutionListResponse(
        data=[InstitutionRead.model_validate(item) for item in institutions],
        request_id=request.state.request_id,
    )


@router.get("/{institution_id}", response_model=InstitutionDetailResponse)
def institution_detail(
    institution_id: int,
    request: Request,
    db: Session = Depends(get_db),
) -> InstitutionDetailResponse:
    institution = get_institution(db, institution_id)
    return InstitutionDetailResponse(
        data=InstitutionRead.model_validate(institution),
        request_id=request.state.request_id,
    )


@router.get("/{institution_id}/departments", response_model=DepartmentListResponse)
def institution_departments(
    institution_id: int,
    request: Request,
    db: Session = Depends(get_db),
    client: TvetPrimeClient = Depends(get_tvet_prime_client),
) -> DepartmentListResponse:
    result = get_departments(
        db,
        client,
        institution_id=institution_id,
        request_id=request.state.request_id,
        cache_hours=settings.tvet_prime_department_cache_hours,
    )
    return _department_response(result, request.state.request_id)


@router.post("/{institution_id}/departments/refresh", response_model=DepartmentListResponse)
def refresh_institution_departments(
    institution_id: int,
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    db: Session = Depends(get_db),
    client: TvetPrimeClient = Depends(get_tvet_prime_client),
) -> DepartmentListResponse:
    result = get_departments(
        db,
        client,
        institution_id=institution_id,
        request_id=request.state.request_id,
        cache_hours=settings.tvet_prime_department_cache_hours,
        force_refresh=True,
        actor=audit_actor(admin, request.state.request_id),
    )
    return _department_response(result, request.state.request_id)


def _department_response(
    result: DepartmentCacheResult, request_id: str
) -> DepartmentListResponse:
    return DepartmentListResponse(
        data=DepartmentListData(
            departments=[DepartmentRead.model_validate(item) for item in result.departments],
            refreshed=result.refreshed,
            synchronized_at=result.synchronized_at,
            expires_at=result.expires_at,
        ),
        request_id=request_id,
    )
