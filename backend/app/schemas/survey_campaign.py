from datetime import UTC, datetime

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.survey import CampaignStatus
from app.schemas.campaign_institution import CampaignInstitutionRead, IssuedLink


def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _nonblank_name(value: str | None) -> str | None:
    if value is not None and not value.strip():
        raise ValueError("name cannot be blank")
    return value


class CampaignCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    survey_version_id: int = Field(gt=0)
    opens_at: AwareDatetime | None = None
    closes_at: AwareDatetime | None = None

    _validate_name = field_validator("name")(_nonblank_name)

    @model_validator(mode="after")
    def valid_date_range(self):
        if self.opens_at and self.closes_at and self.closes_at <= self.opens_at:
            raise ValueError("closes_at must be later than opens_at")
        return self


class CampaignUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    survey_version_id: int | None = Field(default=None, gt=0)
    opens_at: AwareDatetime | None = None
    closes_at: AwareDatetime | None = None
    expected_revision: int = Field(ge=1)

    _validate_name = field_validator("name")(_nonblank_name)


class CampaignMutation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)


class CampaignVersionSummary(BaseModel):
    id: int
    template_id: int
    template_name: str
    version_label: str
    status: str
    locked_at: datetime | None

    _normalize_locked = field_validator("locked_at", mode="before")(_as_utc)


class CampaignSummary(BaseModel):
    id: int
    name: str
    description: str | None
    slug: str
    survey_version_id: int
    status: CampaignStatus
    effective_status: CampaignStatus
    revision: int
    opens_at: datetime | None
    closes_at: datetime | None
    published_at: datetime | None
    closed_at: datetime | None
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime
    institution_count: int = 0
    enabled_institution_count: int = 0
    version: CampaignVersionSummary

    _normalize_datetimes = field_validator(
        "opens_at", "closes_at", "published_at", "closed_at", "archived_at",
        "created_at", "updated_at", mode="before",
    )(_as_utc)


class CampaignRead(CampaignSummary):
    institutions: list[CampaignInstitutionRead] = Field(default_factory=list)


class CampaignListResponse(BaseModel):
    data: list[CampaignSummary]
    request_id: str


class CampaignResponse(BaseModel):
    data: CampaignRead
    request_id: str


class CampaignWithIssuedLinks(BaseModel):
    campaign: CampaignRead
    issued_links: list[IssuedLink]


class CampaignIssuedLinksResponse(BaseModel):
    data: CampaignWithIssuedLinks
    request_id: str


class CampaignValidationIssue(BaseModel):
    code: str
    path: str
    message: str


class CampaignValidationData(BaseModel):
    valid: bool
    errors: list[CampaignValidationIssue]
    warnings: list[CampaignValidationIssue] = Field(default_factory=list)


class CampaignValidationResponse(BaseModel):
    data: CampaignValidationData
    request_id: str
