from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.survey import QuestionType, ScaleKind, SurveyRole
from app.schemas.question_option import MatrixRowRead, QuestionOptionRead


class QuestionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, max_length=64)
    question_type: QuestionType
    prompt: str = Field(min_length=1, max_length=10000)
    is_required: bool = False
    comments_enabled: bool = False
    comments_prompt: str | None = Field(default=None, max_length=255)
    min_choices: int | None = Field(default=None, ge=1)
    max_choices: int | None = Field(default=None, ge=1)
    max_length: int | None = Field(default=None, ge=1, le=5000)
    scale_kind: ScaleKind | None = None
    option_filter_source_question_id: int | None = None
    roles: list[SurveyRole] = Field(default_factory=list)
    expected_revision: int = Field(ge=1)

    @field_validator("roles")
    @classmethod
    def unique_roles(cls, value):
        if len(set(value)) != len(value):
            raise ValueError("Role values must be unique")
        return value


class QuestionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, max_length=64)
    question_type: QuestionType | None = None
    prompt: str | None = Field(default=None, min_length=1, max_length=10000)
    is_required: bool | None = None
    comments_enabled: bool | None = None
    comments_prompt: str | None = Field(default=None, max_length=255)
    min_choices: int | None = Field(default=None, ge=1)
    max_choices: int | None = Field(default=None, ge=1)
    max_length: int | None = Field(default=None, ge=1, le=5000)
    scale_kind: ScaleKind | None = None
    option_filter_source_question_id: int | None = None
    roles: list[SurveyRole] | None = None
    expected_revision: int = Field(ge=1)


class QuestionRead(BaseModel):
    id: int
    section_id: int
    code: str | None
    question_type: str
    prompt: str
    is_required: bool
    comments_enabled: bool
    comments_prompt: str | None
    min_choices: int | None
    max_choices: int | None
    max_length: int | None
    scale_kind: str | None
    option_filter_source_question_id: int | None
    position: int
    roles: list[str]
    options: list[QuestionOptionRead]
    matrix_rows: list[MatrixRowRead]
    created_at: datetime
    updated_at: datetime


class MoveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    direction: str = Field(pattern=r"^(up|down)$")
    expected_revision: int = Field(ge=1)


class RevisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    delete_dependent_rules: bool = False
