import re


_DOMAIN_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")


def normalize_institution_domain(value: str) -> str:
    """Return the canonical ASCII hostname used as an institution identity."""
    candidate = value.strip().lower().rstrip(".")
    if not candidate or "://" in candidate or any(char in candidate for char in "/:@?#"):
        raise ValueError("Institution domain must be a hostname without a scheme or path")

    try:
        candidate = candidate.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise ValueError("Institution domain is invalid") from exc

    if len(candidate) > 253:
        raise ValueError("Institution domain is too long")

    # Laravel's local development tenant is exposed as exactly "localhost".
    # Keep this exception narrow so arbitrary single-label production hosts
    # remain invalid while the integration contract can be exercised locally.
    if candidate == "localhost":
        return candidate

    labels = candidate.split(".")
    if len(labels) < 2 or any(not _DOMAIN_LABEL.fullmatch(label) for label in labels):
        raise ValueError("Institution domain is invalid")
    return candidate
