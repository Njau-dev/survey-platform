from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import settings


class AdminMutationOriginMiddleware(BaseHTTPMiddleware):
    """CSRF boundary for browser cookie-authenticated admin mutations.

    Bearer clients remain suitable for trusted automation. Browser requests with either admin
    cookie must present an Origin configured for this deployment.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        unsafe_admin_request = (
            request.url.path.startswith("/api/v1/admin/")
            and request.method not in {"GET", "HEAD", "OPTIONS"}
        )
        bearer = request.headers.get("authorization", "").lower().startswith("bearer ")
        cookie_authenticated = bool(request.cookies.get("access_token") or request.cookies.get("refresh_token"))
        if unsafe_admin_request and cookie_authenticated and not bearer:
            origin = request.headers.get("origin")
            if origin not in settings.cors_origins:
                return JSONResponse(status_code=403, content={"detail": "Invalid request origin"})
        return await call_next(request)
