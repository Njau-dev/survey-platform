from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user, require_admin_mutation_origin
from app.api.v1.admin.auth import _clear_auth_cookies
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.admin_user import (
    AdminPasswordChange,
    AdminPasswordChangeData,
    AdminPasswordChangeResponse,
    AdminUserCreate,
    AdminUserDetail,
    AdminUserListData,
    AdminUserListResponse,
    AdminUserManagedRead,
    AdminUserResponse,
    AdminUserUpdate,
)
from app.services.admin_user_service import (
    change_admin_password,
    create_admin_user,
    get_admin_user,
    list_admin_users,
    set_admin_active,
    update_admin_user,
)
from app.services.audit_service import audit_actor


router = APIRouter(prefix="/users", tags=["admin users"], dependencies=[Depends(get_current_admin_user)])


@router.get("", response_model=AdminUserListResponse)
def users_index(
    request: Request,
    search: str | None = None,
    status_filter: str = Query(default="active", alias="status", pattern="^(active|inactive|all)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> AdminUserListResponse:
    users, total = list_admin_users(db, search=search, status=status_filter, page=page, page_size=page_size)
    return AdminUserListResponse(
        data=AdminUserListData(
            items=[AdminUserManagedRead.model_validate(user) for user in users], total=total,
            page=page, page_size=page_size,
        ),
        request_id=request.state.request_id,
    )


@router.post("", response_model=AdminUserResponse, status_code=status.HTTP_201_CREATED)
def user_create(
    payload: AdminUserCreate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    _: None = Depends(require_admin_mutation_origin),
    db: Session = Depends(get_db),
) -> AdminUserResponse:
    user = create_admin_user(
        db,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
        actor=audit_actor(admin, request.state.request_id),
        legacy_superuser=admin.is_superuser,
    )
    return AdminUserResponse(data=AdminUserDetail.model_validate(user), request_id=request.state.request_id)


@router.get("/{user_id}", response_model=AdminUserResponse)
def user_detail(user_id: int, request: Request, db: Session = Depends(get_db)) -> AdminUserResponse:
    user = get_admin_user(db, user_id)
    return AdminUserResponse(data=AdminUserDetail.model_validate(user), request_id=request.state.request_id)


@router.patch("/{user_id}", response_model=AdminUserResponse)
def user_patch(
    user_id: int,
    payload: AdminUserUpdate,
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    _: None = Depends(require_admin_mutation_origin),
    db: Session = Depends(get_db),
) -> AdminUserResponse:
    user = update_admin_user(
        db, user_id, full_name=payload.full_name, email=payload.email,
        actor=audit_actor(admin, request.state.request_id),
    )
    return AdminUserResponse(data=AdminUserDetail.model_validate(user), request_id=request.state.request_id)


@router.post("/{user_id}/activate", response_model=AdminUserResponse)
def user_activate(
    user_id: int,
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    _: None = Depends(require_admin_mutation_origin),
    db: Session = Depends(get_db),
) -> AdminUserResponse:
    user = set_admin_active(db, user_id, is_active=True, actor=audit_actor(admin, request.state.request_id))
    return AdminUserResponse(data=AdminUserDetail.model_validate(user), request_id=request.state.request_id)


@router.post("/{user_id}/deactivate", response_model=AdminUserResponse)
def user_deactivate(
    user_id: int,
    request: Request,
    admin: AdminUser = Depends(get_current_admin_user),
    _: None = Depends(require_admin_mutation_origin),
    db: Session = Depends(get_db),
) -> AdminUserResponse:
    user = set_admin_active(db, user_id, is_active=False, actor=audit_actor(admin, request.state.request_id))
    return AdminUserResponse(data=AdminUserDetail.model_validate(user), request_id=request.state.request_id)


@router.post("/{user_id}/change-password", response_model=AdminPasswordChangeResponse)
def user_change_password(
    user_id: int,
    payload: AdminPasswordChange,
    request: Request,
    response: Response,
    admin: AdminUser = Depends(get_current_admin_user),
    _: None = Depends(require_admin_mutation_origin),
    db: Session = Depends(get_db),
) -> AdminPasswordChangeResponse:
    _, self_changed = change_admin_password(
        db,
        user_id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        actor=audit_actor(admin, request.state.request_id),
    )
    if self_changed:
        _clear_auth_cookies(response)
    return AdminPasswordChangeResponse(
        data=AdminPasswordChangeData(user_id=user_id, self_changed=self_changed),
        request_id=request.state.request_id,
    )
