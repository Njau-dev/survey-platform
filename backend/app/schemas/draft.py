from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class DraftAnswerInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: int = Field(gt=0)
    value: dict[str, object] | None = None
    comment_text: str | None = Field(default=None, max_length=2000)


class DraftSaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expected_revision: int = Field(ge=1)
    last_section_id: int | None = Field(default=None, gt=0)
    answers: list[DraftAnswerInput] = Field(default_factory=list, max_length=500)


class DraftAnswerRead(BaseModel):
    question_id: int
    value: dict[str, object] | None
    comment_text: str | None


class DraftProgress(BaseModel):
    completed_units: int
    total_units: int
    percent: int


class DraftRead(BaseModel):
    revision: int
    last_section_id: int | None
    last_saved_at: datetime
    answers: list[DraftAnswerRead]
    visible_section_ids: list[int]
    visible_question_ids: list[int]
    available_option_ids: dict[int, list[int]]
    progress: DraftProgress


class DraftResponseEnvelope(BaseModel):
    data: DraftRead
    request_id: str
