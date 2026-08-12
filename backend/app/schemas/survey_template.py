from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.survey import TemplateStatus
from app.schemas.question_rule import QuestionRuleRead
from app.schemas.survey_section import SectionRead


class TemplateCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)


class TemplateUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    status: TemplateStatus | None = None
    expected_revision: int = Field(ge=1)


class TemplateDuplicateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=150)
    expected_revision: int = Field(ge=1)


class TemplateSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    status: str
    revision: int
    current_locked_version_id: int | None
    created_at: datetime
    updated_at: datetime


class TemplateRead(TemplateSummary):
    sections: list[SectionRead]
    rules: list[QuestionRuleRead]


class TemplateListResponse(BaseModel):
    data: list[TemplateSummary]
    request_id: str


class TemplateResponse(BaseModel):
    data: TemplateRead
    request_id: str


class ValidationIssue(BaseModel):
    code: str
    message: str
    entity_type: str | None = None
    entity_id: int | None = None


class ValidationData(BaseModel):
    valid: bool
    errors: list[ValidationIssue]
    warnings: list[ValidationIssue] = Field(default_factory=list)


class ValidationResponse(BaseModel):
    data: ValidationData
    request_id: str
