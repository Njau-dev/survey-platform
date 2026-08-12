from contextlib import asynccontextmanager
import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError

from app.api.v1.health import router as health_router
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import IntegrationError, SurveyError
from app.core.logging import configure_logging
from app.db.init_db import seed_initial_admin
from app.integrations.tvet_prime_client import TvetPrimeClient
from app.middleware.request_logging import RequestLoggingMiddleware
from app.middleware.admin_origin import AdminMutationOriginMiddleware


configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    integration_client: TvetPrimeClient | None = None
    if settings.tvet_prime_integration_configured:
        integration_token = settings.tvet_prime_survey_integration_token
        assert integration_token is not None
        integration_client = TvetPrimeClient(
            base_url=settings.tvet_prime_api_base_url or "",
            token=integration_token.get_secret_value(),
        )
    application.state.tvet_prime_client = integration_client
    seed_initial_admin()
    try:
        yield
    finally:
        if integration_client is not None:
            integration_client.close()


app = FastAPI(
    title="TVET Prime Survey API",
    version="0.1.0",
    debug=settings.app_debug,
    docs_url="/docs" if settings.app_env.lower() != "production" else None,
    redoc_url="/redoc" if settings.app_env.lower() != "production" else None,
    openapi_url="/openapi.json" if settings.app_env.lower() != "production" else None,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(AdminMutationOriginMiddleware)


@app.exception_handler(IntegrationError)
async def integration_error_handler(request: Request, exc: IntegrationError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", str(uuid4()))
    logger.warning(
        "integration_request_failed",
        extra={
            "request_id": request_id,
            "status_code": exc.status_code,
            "outcome": "error",
            "error_category": exc.code,
        },
    )
    headers = {"X-Request-ID": request_id}
    if exc.retry_after is not None:
        headers["Retry-After"] = str(exc.retry_after)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {"code": exc.code, "message": exc.message},
            "request_id": request_id,
        },
        headers=headers,
    )


@app.exception_handler(SurveyError)
async def survey_error_handler(request: Request, exc: SurveyError) -> JSONResponse:
    request_id = getattr(request.state, "request_id", str(uuid4()))
    error: dict[str, object] = {"code": exc.code, "message": exc.message}
    if exc.details is not None:
        error["details"] = exc.details
    headers = {"X-Request-ID": request_id}
    public_survey_route = request.url.path.startswith("/api/v1/public/surveys/")
    admin_reporting_route = (
        request.url.path.startswith("/api/v1/admin/campaigns/")
        and ("/analytics" in request.url.path or "/exports" in request.url.path)
    )
    if public_survey_route or admin_reporting_route:
        headers["Cache-Control"] = "no-store"
    if public_survey_route:
        headers.update(
            {
                "Pragma": "no-cache",
                "Referrer-Policy": "no-referrer",
            }
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": error, "request_id": request_id},
        headers=headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    public_survey_route = request.url.path.startswith("/api/v1/public/surveys/")
    admin_reporting_route = (
        request.url.path.startswith("/api/v1/admin/campaigns/")
        and ("/analytics" in request.url.path or "/exports" in request.url.path)
    )
    if not public_survey_route and not admin_reporting_route:
        return await request_validation_exception_handler(request, exc)
    request_id = getattr(request.state, "request_id", str(uuid4()))
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "request_invalid",
                "message": "The survey request is invalid.",
            },
            "request_id": request_id,
        },
        headers={
            "X-Request-ID": request_id,
            "Cache-Control": "no-store",
            **(
                {"Pragma": "no-cache", "Referrer-Policy": "no-referrer"}
                if public_survey_route
                else {}
            ),
        },
    )

app.include_router(api_router, prefix="/api/v1")
# Root-level alias for container and reverse-proxy health checks.
app.include_router(health_router, include_in_schema=False)
