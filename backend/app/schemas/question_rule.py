from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.survey import RuleAction, RuleOperator


class QuestionRuleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operator: RuleOperator
    comparison_option_id: int | None = None
    comparison_value: str | None = Field(default=None, max_length=2000)
    action: RuleAction
    target_question_id: int | None = None
    target_section_id: int | None = None
    expected_revision: int = Field(ge=1)

    @model_validator(mode="after")
    def exactly_one_target(self):
        if (self.target_question_id is None) == (self.target_section_id is None):
            raise ValueError("Exactly one rule target is required")
        return self


class QuestionRuleUpdate(QuestionRuleCreate):
    pass


class QuestionRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_question_id: int
    operator: str
    comparison_option_id: int | None
    comparison_value: str | None
    action: str
    target_question_id: int | None
    target_section_id: int | None
    position: int
    created_at: datetime
    updated_at: datetime
