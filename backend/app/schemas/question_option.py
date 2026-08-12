from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class QuestionOptionCreate(StrictModel):
    label: str = Field(min_length=1, max_length=255)
    score: int | None = Field(default=None, ge=1, le=5)
    is_exclusion_option: bool = False
    source_option_id: int | None = None
    expected_revision: int = Field(ge=1)


class QuestionOptionUpdate(StrictModel):
    label: str | None = Field(default=None, min_length=1, max_length=255)
    score: int | None = Field(default=None, ge=1, le=5)
    is_exclusion_option: bool | None = None
    source_option_id: int | None = None
    expected_revision: int = Field(ge=1)


class QuestionOptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    label: str
    score: int | None
    is_exclusion_option: bool
    source_option_id: int | None
    position: int
    created_at: datetime
    updated_at: datetime


class MatrixRowCreate(StrictModel):
    code: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=500)
    expected_revision: int = Field(ge=1)


class MatrixRowUpdate(StrictModel):
    code: str | None = Field(default=None, min_length=1, max_length=64)
    label: str | None = Field(default=None, min_length=1, max_length=500)
    expected_revision: int = Field(ge=1)


class MatrixRowRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    question_id: int
    code: str
    label: str
    position: int
    created_at: datetime
    updated_at: datetime
