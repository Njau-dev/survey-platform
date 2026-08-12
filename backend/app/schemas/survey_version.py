from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.survey_template import TemplateRead


class VersionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version_label: str = Field(min_length=3, max_length=15)
    expected_revision: int = Field(ge=1)


class VersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    template_id: int
    version_label: str
    version_major: int
    version_minor: int
    snapshot_name: str
    snapshot_description: str | None
    status: str
    source_template_revision: int
    content_hash: str
    locked_at: datetime | None
    created_at: datetime
    updated_at: datetime


class VersionRead(VersionSummary):
    definition: TemplateRead


class VersionListResponse(BaseModel):
    data: list[VersionSummary]
    request_id: str


class VersionResponse(BaseModel):
    data: VersionRead
    request_id: str


class PreviewAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: int
    option_ids: list[int] = Field(default_factory=list)
    text: str | None = Field(default=None, max_length=5000)


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: str
    answers: list[PreviewAnswer] = Field(default_factory=list)


class PreviewData(BaseModel):
    visible_section_ids: list[int]
    visible_question_ids: list[int]
    available_option_ids: dict[int, list[int]]


class PreviewResponse(BaseModel):
    data: PreviewData
    request_id: str
