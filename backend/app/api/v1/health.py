from typing import Literal

from fastapi import APIRouter, Response, status
from pydantic import BaseModel
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.session import check_database_connection

router = APIRouter(tags=["health"])


class HealthCheck(BaseModel):
    status: Literal["ok", "error"]
    message: str


class HealthResponse(BaseModel):
    status: Literal["ok", "error"]
    service: str
    environment: str
    checks: dict[str, HealthCheck]


@router.get("/health", response_model=HealthResponse)
def health_check(response: Response) -> HealthResponse:
    """Report API readiness, including its database connection."""
    try:
        check_database_connection()
        database = HealthCheck(status="ok", message="connection successful")
        overall_status: Literal["ok", "error"] = "ok"
    except SQLAlchemyError:
        database = HealthCheck(status="error", message="connection failed")
        overall_status = "error"
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return HealthResponse(
        status=overall_status,
        service="survey-api",
        environment=settings.app_env,
        checks={"database": database},
    )
