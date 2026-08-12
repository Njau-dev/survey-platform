from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_admin_user
from app.core.config import settings
from app.core.security import InvalidTokenError, decode_token
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.middleware.rate_limit import admin_login_limiter_key, admin_login_rate_limiter
from app.schemas.admin_user import AdminUserRead
from app.schemas.auth import AuthResponse, LoginRequest, MessageResponse
from app.services.auth_service import (
    authenticate_admin,
    get_admin_by_id,
    issue_token_pair,
)

router = APIRouter(prefix="/auth", tags=["admin auth"])

ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    common = {
        "httponly": True,
        "secure": settings.auth_cookie_secure,
        "samesite": "lax",
        "path": "/",
    }
    response.set_cookie(
        ACCESS_COOKIE,
        access_token,
        max_age=settings.jwt_access_token_expire_minutes * 60,
        **common,
    )
    response.set_cookie(
        REFRESH_COOKIE,
        refresh_token,
        max_age=settings.jwt_refresh_token_expire_days * 24 * 60 * 60,
        **common,
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(
        ACCESS_COOKIE,
        path="/",
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.delete_cookie(
        REFRESH_COOKIE,
        path="/",
        secure=settings.auth_cookie_secure,
        httponly=True,
        samesite="lax",
    )


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
    request: Request = None,
) -> AuthResponse:
    if request is not None:
        try:
            admin_login_rate_limiter.enforce(
                admin_login_limiter_key(request, payload.email),
                limit=settings.admin_login_rate_limit,
                window_seconds=settings.admin_login_rate_window_seconds,
            )
        except Exception as exc:
            from app.core.exceptions import SurveyError

            if isinstance(exc, SurveyError):
                # Authentication response behavior deliberately stays independent from the survey envelope.
                raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=exc.message) from None
            raise
    user = authenticate_admin(db, payload.email, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )

    access_token, refresh_token = issue_token_pair(user)
    _set_auth_cookies(response, access_token, refresh_token)
    return AuthResponse(user=AdminUserRead.model_validate(user))


@router.post("/refresh", response_model=AuthResponse)
def refresh(
    response: Response,
    db: Session = Depends(get_db),
    refresh_token: str | None = Cookie(default=None),
) -> AuthResponse:
    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token required")

    try:
        payload = decode_token(refresh_token, "refresh")
        user = get_admin_by_id(db, int(payload["sub"]))
        token_version = int(payload["ver"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        user = None
        token_version = None

    if user is None or not user.is_active or token_version != user.auth_version:
        _clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session")

    access_token, rotated_refresh_token = issue_token_pair(user)
    _set_auth_cookies(response, access_token, rotated_refresh_token)
    return AuthResponse(user=AdminUserRead.model_validate(user))


@router.get("/me", response_model=AdminUserRead)
def me(current_user: AdminUser = Depends(get_current_admin_user)) -> AdminUser:
    return current_user


@router.post("/logout", response_model=MessageResponse)
def logout(response: Response) -> MessageResponse:
    _clear_auth_cookies(response)
    return MessageResponse(message="Logged out successfully")
