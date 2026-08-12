from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.survey import SurveyRole
from app.schemas.survey_question import QuestionRead


class SectionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    roles: list[SurveyRole] = Field(default_factory=list)
    expected_revision: int = Field(ge=1)

    @field_validator("roles")
    @classmethod
    def unique_roles(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("Role values must be unique")
        return value


class SectionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    roles: list[SurveyRole] | None = None
    expected_revision: int = Field(ge=1)


class SectionRead(BaseModel):
    id: int
    title: str
    description: str | None
    position: int
    roles: list[str]
    questions: list[QuestionRead]
    created_at: datetime
    updated_at: datetime
