import asyncio
import json
import logging
from uuid import uuid4

import httpx
import pytest

from app.core.exceptions import IntegrationAuthenticationError, IntegrationContractError
from app.integrations.tvet_prime_client import TvetPrimeClient
from app.services.verification_service import verify_respondent


def test_client_sends_server_authentication_and_request_id(caplog) -> None:
    request_id = str(uuid4())

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer integration-secret"
        assert request.headers["Accept"] == "application/json"
        assert request.headers["X-Request-ID"] == request_id
        return httpx.Response(
            200,
            headers={"X-Request-ID": request_id},
            json={
                "data": [
                    {
                        "name": " Example Technical Institute ",
                        "domain": "EXAMPLE.TvetPrime.co.ke.",
                    }
                ]
            },
        )

    client = TvetPrimeClient(
        base_url="https://app.example.test/api/integrations/surveys/v1",
        token="integration-secret",
        transport=httpx.MockTransport(handler),
    )
    try:
        with caplog.at_level(logging.INFO, logger="app.integrations.tvet_prime_client"):
            institutions = client.institutions(request_id=request_id)
    finally:
        client.close()

    assert institutions[0].name == "Example Technical Institute"
    assert institutions[0].domain == "example.tvetprime.co.ke"
    assert "integration-secret" not in caplog.text


def test_client_accepts_explicit_localhost_in_development_snapshot() -> None:
    client = TvetPrimeClient(
        base_url="http://host.docker.internal:8001/api/integrations/surveys/v1",
        token="integration-secret",
        transport=httpx.MockTransport(
            lambda _: httpx.Response(
                200,
                json={
                    "data": [
                        {"name": "TVETPRIME", "domain": "localhost"},
                        {
                            "name": "Kaimosi National Polytechnic",
                            "domain": "kaimosi.localhost",
                        },
                    ]
                },
            )
        ),
    )
    try:
        institutions = client.institutions(request_id=str(uuid4()))
    finally:
        client.close()

    assert [institution.domain for institution in institutions] == [
        "localhost",
        "kaimosi.localhost",
    ]


def test_client_translates_authentication_failure() -> None:
    client = TvetPrimeClient(
        base_url="https://app.example.test/api/integrations/surveys/v1",
        token="integration-secret",
        transport=httpx.MockTransport(lambda _: httpx.Response(401, json={"error": {}})),
    )
    try:
        with pytest.raises(IntegrationAuthenticationError):
            client.health(request_id=str(uuid4()))
    finally:
        client.close()


def test_client_rejects_contract_mismatch() -> None:
    client = TvetPrimeClient(
        base_url="https://app.example.test/api/integrations/surveys/v1",
        token="integration-secret",
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=b"not-json")),
    )
    try:
        with pytest.raises(IntegrationContractError):
            client.health(request_id=str(uuid4()))
    finally:
        client.close()


def test_verification_service_uses_trusted_domain_and_public_route_is_now_exposed() -> None:
    request_id = str(uuid4())

    def handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        assert payload == {
            "domain": "example.tvetprime.co.ke",
            "identifier": "User@Example.COM",
        }
        return httpx.Response(
            200,
            headers={"X-Request-ID": request_id},
            json={
                "verified": True,
                "institution": {
                    "name": "Example Technical Institute",
                    "domain": "example.tvetprime.co.ke",
                },
                "respondent": {
                    "department": None,
                    "roles": ["system_administrator"],
                },
            },
        )

    client = TvetPrimeClient(
        base_url="https://app.example.test/api/integrations/surveys/v1",
        token="integration-secret",
        transport=httpx.MockTransport(handler),
    )
    try:
        result = verify_respondent(
            client,
            trusted_institution_domain="EXAMPLE.TVETPRIME.CO.KE.",
            identifier=" User@Example.COM ",
            request_id=request_id,
        )
    finally:
        client.close()

    assert result.verified is True

    from app.main import app

    assert any("/public/surveys/" in path for path in app.openapi()["paths"])


def test_integration_error_uses_new_envelope_without_changing_http_exceptions() -> None:
    from starlette.requests import Request

    from app.main import app, integration_error_handler

    request_id = str(uuid4())
    request = Request(
        {
            "type": "http",
            "method": "GET",
            "path": "/api/v1/admin/integrations/tvet-prime/health",
            "headers": [],
            "state": {"request_id": request_id},
            "app": app,
        }
    )
    response = asyncio.run(
        integration_error_handler(request, IntegrationAuthenticationError())
    )
    body = json.loads(response.body)

    assert response.status_code == 503
    assert body == {
        "error": {
            "code": "integration_authentication_failed",
            "message": "TVET Prime integration authentication failed.",
        },
        "request_id": request_id,
    }
