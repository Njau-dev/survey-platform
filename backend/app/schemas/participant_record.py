from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class VerificationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identifier: str = Field(min_length=1, max_length=320)


class RoleSelectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str = Field(min_length=1, max_length=50)


class ParticipationContext(BaseModel):
    status: str
    campaign_name: str
    institution_name: str
    department_name: str | None = None
    selected_role: str | None = None
    allowed_roles: list[str] = Field(default_factory=list)
    role_selection_expires_at: datetime | None = None
    resume_available: bool = False


class ParticipationResponse(BaseModel):
    data: ParticipationContext
    request_id: str
