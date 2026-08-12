from dataclasses import dataclass


@dataclass(eq=False)
class IntegrationError(Exception):
    code: str
    message: str
    status_code: int = 503
    retry_after: int | None = None

    def __str__(self) -> str:
        return self.code


class IntegrationConfigurationError(IntegrationError):
    def __init__(self) -> None:
        super().__init__(
            code="integration_not_configured",
            message="The TVET Prime integration is not configured.",
            status_code=503,
        )


class IntegrationAuthenticationError(IntegrationError):
    def __init__(self) -> None:
        super().__init__(
            code="integration_authentication_failed",
            message="TVET Prime integration authentication failed.",
            status_code=503,
        )


class IntegrationInstitutionNotFoundError(IntegrationError):
    def __init__(self, *, local: bool = False) -> None:
        super().__init__(
            code="institution_not_found" if local else "institution_not_active_upstream",
            message=(
                "Institution not found."
                if local
                else "The institution is not active in TVET Prime. Synchronize institutions and try again."
            ),
            status_code=404 if local else 409,
        )


class IntegrationRateLimitError(IntegrationError):
    def __init__(self, retry_after: int | None = None) -> None:
        super().__init__(
            code="integration_rate_limited",
            message="TVET Prime is temporarily rate limiting integration requests.",
            status_code=429,
            retry_after=retry_after,
        )


class IntegrationUnavailableError(IntegrationError):
    def __init__(self) -> None:
        super().__init__(
            code="integration_unavailable",
            message="TVET Prime is temporarily unavailable.",
            status_code=503,
        )


class IntegrationContractError(IntegrationError):
    def __init__(self, code: str = "integration_contract_mismatch") -> None:
        super().__init__(
            code=code,
            message="TVET Prime returned an invalid integration response.",
            status_code=502,
        )


class SuspiciousInstitutionSnapshotError(IntegrationError):
    def __init__(self) -> None:
        super().__init__(
            code="suspicious_empty_institution_snapshot",
            message="TVET Prime returned an empty institution snapshot; no local records were changed.",
            status_code=502,
        )


class IntegrationPersistenceError(IntegrationError):
    def __init__(self) -> None:
        super().__init__(
            code="integration_cache_update_failed",
            message="The integration cache could not be updated.",
            status_code=500,
        )


@dataclass(eq=False)
class SurveyError(Exception):
    code: str
    message: str
    status_code: int = 400
    details: list[dict[str, object]] | None = None

    def __str__(self) -> str:
        return self.code
