from datetime import datetime

from pydantic import BaseModel, Field


class PublicSurveyContext(BaseModel):
    state: str
    campaign_name: str
    campaign_description: str | None
    institution_name: str
    questionnaire_name: str
    questionnaire_description: str | None
    version_label: str
    opens_at: datetime | None
    closes_at: datetime | None


class PublicSurveyContextResponse(BaseModel):
    data: PublicSurveyContext
    request_id: str


class PublicOption(BaseModel):
    id: int
    label: str
    is_exclusion_option: bool
    source_option_id: int | None
    position: int


class PublicMatrixRow(BaseModel):
    id: int
    code: str
    label: str
    position: int


class PublicRule(BaseModel):
    id: int
    source_question_id: int
    operator: str
    comparison_option_id: int | None
    comparison_value: str | None
    action: str
    target_question_id: int | None
    target_section_id: int | None
    position: int


class PublicQuestion(BaseModel):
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
    options: list[PublicOption] = Field(default_factory=list)
    matrix_rows: list[PublicMatrixRow] = Field(default_factory=list)


class PublicSection(BaseModel):
    id: int
    title: str
    description: str | None
    position: int
    questions: list[PublicQuestion] = Field(default_factory=list)


class PublicDefinition(BaseModel):
    campaign_name: str
    institution_name: str
    questionnaire_name: str
    questionnaire_description: str | None
    version_label: str
    selected_role: str
    sections: list[PublicSection]
    rules: list[PublicRule]
    initial_visible_section_ids: list[int]
    initial_visible_question_ids: list[int]
    available_option_ids: dict[int, list[int]]


class PublicDefinitionResponse(BaseModel):
    data: PublicDefinition
    request_id: str
