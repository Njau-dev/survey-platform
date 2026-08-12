from collections.abc import Mapping
import logging
from time import monotonic, sleep
from typing import Literal
from urllib.parse import quote
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from app.core.exceptions import (
    IntegrationAuthenticationError,
    IntegrationContractError,
    IntegrationInstitutionNotFoundError,
    IntegrationRateLimitError,
    IntegrationUnavailableError,
)
from app.utils.validators import normalize_institution_domain


logger = logging.getLogger(__name__)


class TvetPrimeInstitution(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    name: str = Field(min_length=1, max_length=255)
    domain: str

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Institution name is required")
        return normalized

    @field_validator("domain")
    @classmethod
    def normalize_domain(cls, value: str) -> str:
        return normalize_institution_domain(value)


class TvetPrimeDepartment(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True, populate_by_name=True)

    external_id: int = Field(alias="id", gt=0)
    name: str = Field(min_length=1, max_length=255)

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Department name is required")
        return normalized


class TvetPrimeHealth(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    status: Literal["available"]


class _InstitutionEnvelope(BaseModel):
    model_config = ConfigDict(extra="ignore")

    data: list[TvetPrimeInstitution]


class _DepartmentEnvelope(BaseModel):
    model_config = ConfigDict(extra="ignore")

    data: list[TvetPrimeDepartment]


class VerifiedInstitution(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    name: str = Field(min_length=1, max_length=255)
    domain: str

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Institution name is required")
        return normalized

    @field_validator("domain")
    @classmethod
    def normalize_domain(cls, value: str) -> str:
        return normalize_institution_domain(value)


class VerifiedRespondent(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    department: TvetPrimeDepartment | None
    roles: list[str]

    @field_validator("roles")
    @classmethod
    def normalize_roles(cls, values: list[str]) -> list[str]:
        normalized = [value.strip().lower() for value in values if value.strip()]
        if not normalized or len(normalized) != len(set(normalized)):
            raise ValueError("Verified roles must be non-empty and unique")
        return normalized


class RespondentVerificationResult(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    verified: bool
    institution: VerifiedInstitution | None = None
    respondent: VerifiedRespondent | None = None
    code: str | None = None
    message: str | None = None

    @field_validator("code", "message")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    def validate_contract(self) -> "RespondentVerificationResult":
        if self.verified:
            if self.institution is None or self.respondent is None:
                raise IntegrationContractError()
        elif self.code != "unable_to_verify" or not self.message:
            raise IntegrationContractError()
        return self


class TvetPrimeClient:
    """Synchronous, pooled client for the server-to-server Laravel contract."""

    def __init__(
        self,
        *,
        base_url: str,
        token: str,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        parsed_base_url = httpx.URL(base_url)
        if (
            parsed_base_url.scheme not in {"http", "https"}
            or not parsed_base_url.host
            or parsed_base_url.userinfo
            or parsed_base_url.query
            or parsed_base_url.fragment
        ):
            raise ValueError("TVET Prime base URL must be an HTTP(S) URL without credentials or query data")
        if not token.strip():
            raise ValueError("TVET Prime integration token must not be empty")

        self._client = httpx.Client(
            base_url=base_url.rstrip("/") + "/",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            },
            timeout=httpx.Timeout(connect=2.0, read=5.0, write=3.0, pool=1.0),
            limits=httpx.Limits(
                max_connections=20,
                max_keepalive_connections=10,
                keepalive_expiry=30.0,
            ),
            follow_redirects=False,
            transport=transport,
        )

    def close(self) -> None:
        self._client.close()

    def health(self, *, request_id: str) -> TvetPrimeHealth:
        response = self._request("GET", "health", operation="health", request_id=request_id, retries=1)
        return self._validate_json(response, TvetPrimeHealth)

    def institutions(self, *, request_id: str) -> list[TvetPrimeInstitution]:
        response = self._request(
            "GET",
            "institutions",
            operation="institutions_list",
            request_id=request_id,
            retries=2,
            read_timeout=10.0,
        )
        return self._validate_json(response, _InstitutionEnvelope).data

    def departments(
        self, *, domain: str, request_id: str
    ) -> list[TvetPrimeDepartment]:
        normalized_domain = normalize_institution_domain(domain)
        response = self._request(
            "GET",
            f"institutions/{quote(normalized_domain, safe='')}/departments",
            operation="departments_list",
            request_id=request_id,
            institution_domain=normalized_domain,
            retries=1,
        )
        return self._validate_json(response, _DepartmentEnvelope).data

    def verify_respondent(
        self, *, domain: str, identifier: str, request_id: str
    ) -> RespondentVerificationResult:
        normalized_domain = normalize_institution_domain(domain)
        response = self._request(
            "POST",
            "respondents/verify",
            operation="respondent_verify",
            request_id=request_id,
            institution_domain=normalized_domain,
            json={"domain": normalized_domain, "identifier": identifier},
            retries=0,
        )
        result = self._validate_json(response, RespondentVerificationResult)
        return result.validate_contract()

    def _request(
        self,
        method: str,
        path: str,
        *,
        operation: str,
        request_id: str,
        retries: int,
        institution_domain: str | None = None,
        json: Mapping[str, object] | None = None,
        read_timeout: float | None = None,
    ) -> httpx.Response:
        started_at = monotonic()
        timeout = (
            httpx.Timeout(connect=2.0, read=read_timeout, write=3.0, pool=1.0)
            if read_timeout is not None
            else None
        )

        for attempt in range(retries + 1):
            try:
                if timeout is None:
                    response = self._client.request(
                        method,
                        path,
                        headers={"X-Request-ID": request_id},
                        json=json,
                    )
                else:
                    response = self._client.request(
                        method,
                        path,
                        headers={"X-Request-ID": request_id},
                        json=json,
                        timeout=timeout,
                    )
            except httpx.TransportError:
                if attempt < retries:
                    sleep(0.1 * (2**attempt))
                    continue
                self._log_call(
                    operation=operation,
                    request_id=request_id,
                    institution_domain=institution_domain,
                    status_code=None,
                    started_at=started_at,
                    outcome="transport_error",
                    error_category="transport_error",
                )
                raise IntegrationUnavailableError() from None

            if response.status_code in {502, 503, 504} and attempt < retries:
                sleep(0.1 * (2**attempt))
                continue
            break

        upstream_request_id = _safe_upstream_request_id(response.headers.get("X-Request-ID"))
        if 200 <= response.status_code < 300:
            self._log_call(
                operation=operation,
                request_id=request_id,
                upstream_request_id=upstream_request_id,
                institution_domain=institution_domain,
                status_code=response.status_code,
                started_at=started_at,
                outcome="success",
            )
            return response

        self._log_call(
            operation=operation,
            request_id=request_id,
            upstream_request_id=upstream_request_id,
            institution_domain=institution_domain,
            status_code=response.status_code,
            started_at=started_at,
            outcome="upstream_error",
            error_category=f"upstream_http_{response.status_code}",
        )
        self._raise_for_status(response, operation=operation)
        raise AssertionError("unreachable")

    @staticmethod
    def _validate_json(response: httpx.Response, model: type[BaseModel]):
        try:
            return model.model_validate(response.json())
        except (ValueError, ValidationError, TypeError):
            raise IntegrationContractError() from None

    @staticmethod
    def _raise_for_status(response: httpx.Response, *, operation: str) -> None:
        if response.status_code == 401:
            raise IntegrationAuthenticationError()
        if response.status_code == 404:
            if operation in {"departments_list", "respondent_verify"}:
                raise IntegrationInstitutionNotFoundError()
            raise IntegrationContractError(code="upstream_endpoint_not_found")
        if response.status_code == 422:
            raise IntegrationContractError(code="upstream_request_rejected")
        if response.status_code == 429:
            raise IntegrationRateLimitError(_retry_after(response.headers.get("Retry-After")))
        if response.status_code in {502, 503, 504}:
            raise IntegrationUnavailableError()
        if response.status_code >= 500:
            raise IntegrationContractError(code="upstream_unexpected_error")
        raise IntegrationContractError(code="upstream_unexpected_status")

    @staticmethod
    def _log_call(
        *,
        operation: str,
        request_id: str,
        started_at: float,
        outcome: str,
        institution_domain: str | None = None,
        upstream_request_id: str | None = None,
        status_code: int | None = None,
        error_category: str | None = None,
    ) -> None:
        logger.info(
            "tvet_prime_request",
            extra={
                "operation": operation,
                "request_id": request_id,
                "upstream_request_id": upstream_request_id,
                "institution_domain": institution_domain,
                "status_code": status_code,
                "duration_ms": round((monotonic() - started_at) * 1000, 2),
                "outcome": outcome,
                "error_category": error_category,
            },
        )


def _safe_upstream_request_id(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return str(UUID(value))
    except ValueError:
        return None


def _retry_after(value: str | None) -> int | None:
    if not value:
        return None
    try:
        seconds = int(value)
    except ValueError:
        return None
    return min(max(seconds, 1), 300)
