from fastapi import Response, status
from sqlalchemy.exc import OperationalError

from app.api.v1 import health
from app.main import app


def test_health_response(monkeypatch) -> None:
    monkeypatch.setattr(health, "check_database_connection", lambda: None)

    http_response = Response()
    response = health.health_check(http_response)

    assert response.status == "ok"
    assert response.service == "survey-api"
    assert response.checks["database"].status == "ok"
    assert http_response.status_code == status.HTTP_200_OK


def test_health_response_when_database_is_unavailable(monkeypatch) -> None:
    def fail_connection() -> None:
        raise OperationalError("SELECT 1", {}, Exception("database unavailable"))

    monkeypatch.setattr(health, "check_database_connection", fail_connection)

    http_response = Response()
    response = health.health_check(http_response)

    assert response.status == "error"
    assert response.checks["database"].status == "error"
    assert http_response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE


def test_versioned_health_is_in_openapi_schema() -> None:
    assert "/api/v1/health" in app.openapi()["paths"]
