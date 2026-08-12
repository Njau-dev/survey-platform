from fastapi import Cookie, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import InvalidTokenError, decode_token
from app.core.exceptions import IntegrationConfigurationError
from app.db.session import get_db
from app.integrations.tvet_prime_client import TvetPrimeClient
from app.models.admin_user import AdminUser
from app.services.auth_service import get_admin_by_id


def get_current_admin_user(
    db: Session = Depends(get_db),
    access_token: str | None = Cookie(default=None),
    authorization: str | None = Header(default=None),
) -> AdminUser:
    token = access_token
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()

    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if not token:
        raise credentials_error

    try:
        payload = decode_token(token, "access")
        user_id = int(payload["sub"])
        token_version = int(payload["ver"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise credentials_error from None

    user = get_admin_by_id(db, user_id)
    if user is None or not user.is_active or token_version != user.auth_version:
        raise credentials_error
    return user


def require_admin_mutation_origin(
    request: Request,
    access_token: str | None = Cookie(default=None),
    authorization: str | None = Header(default=None),
) -> None:
    """Require an allowed browser Origin for unsafe cookie-authenticated admin calls.

    Bearer-token clients are intentionally left available for automation. Browsers send Origin on
    unsafe fetch requests, so a missing Origin on a cookie request is rejected instead of treated
    as same-site by assumption.
    """
    if authorization and authorization.lower().startswith("bearer "):
        return
    if not access_token:
        return
    origin = request.headers.get("origin")
    if origin in settings.cors_origins:
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid request origin")


def get_tvet_prime_client(request: Request) -> TvetPrimeClient:
    client = getattr(request.app.state, "tvet_prime_client", None)
    if client is None:
        raise IntegrationConfigurationError()
    return client
