from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class CampaignInstitutionSet(BaseModel):
    model_config = ConfigDict(extra="forbid")

    institution_ids: list[int] = Field(default_factory=list, max_length=500)
    expected_revision: int = Field(ge=1)


class CampaignInstitutionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool
    expected_revision: int = Field(ge=1)


class LinkRegenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)


class CampaignInstitutionRead(BaseModel):
    id: int
    campaign_id: int
    institution_id: int
    institution_name_snapshot: str
    institution_domain_snapshot: str
    institution_slug: str
    token_prefix: str
    public_url: str | None = None
    enabled: bool
    current_institution_active: bool
    token_issued_at: datetime
    created_at: datetime
    updated_at: datetime

    _normalize_datetimes = field_validator(
        "token_issued_at", "created_at", "updated_at", mode="before"
    )(_as_utc)


class IssuedLink(BaseModel):
    campaign_institution_id: int
    institution_name: str
    token_prefix: str
    public_url: str


class IssuedLinkData(BaseModel):
    campaign_revision: int
    distribution: CampaignInstitutionRead
    issued_link: IssuedLink


class IssuedLinkResponse(BaseModel):
    data: IssuedLinkData
    request_id: str
