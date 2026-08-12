from app.integrations.tvet_prime_client import RespondentVerificationResult, TvetPrimeClient
from app.utils.validators import normalize_institution_domain


def verify_respondent(
    client: TvetPrimeClient,
    *,
    trusted_institution_domain: str,
    identifier: str,
    request_id: str,
) -> RespondentVerificationResult:
    """Verify against a trusted stored domain; this service is not publicly routed yet."""
    normalized_identifier = identifier.strip()
    if not normalized_identifier or len(normalized_identifier) > 320:
        raise ValueError("Identifier must contain between 1 and 320 characters")

    return client.verify_respondent(
        domain=normalize_institution_domain(trusted_institution_domain),
        identifier=normalized_identifier,
        request_id=request_id,
    )
