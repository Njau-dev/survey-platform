from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.core.survey import QuestionType, RuleAction, RuleOperator, ScaleKind, SurveyRole


class SeedModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SeedOption(SeedModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=100)
    label: str = Field(min_length=1, max_length=255)
    score: int | None = Field(default=None, ge=1, le=5)
    is_exclusion_option: bool = False
    source_option_key: str | None = None


class SeedMatrixRow(SeedModel):
    code: str = Field(pattern=r"^[A-Z][A-Z0-9_]*$", max_length=64)
    label: str = Field(min_length=1, max_length=500)


class SeedQuestion(SeedModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=100)
    code: str | None = Field(default=None, pattern=r"^[A-Z][A-Z0-9_]*$", max_length=64)
    question_type: QuestionType
    prompt: str = Field(min_length=1, max_length=10000)
    is_required: bool = False
    comments_enabled: bool = False
    comments_prompt: str | None = Field(default=None, max_length=255)
    min_choices: int | None = Field(default=None, ge=1)
    max_choices: int | None = Field(default=None, ge=1)
    max_length: int | None = Field(default=None, ge=1, le=5000)
    scale_kind: ScaleKind | None = None
    option_filter_source_key: str | None = None
    roles: list[SurveyRole] = Field(default_factory=list)
    option_set: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_]*$")
    options: list[SeedOption] = Field(default_factory=list)
    matrix_rows: list[SeedMatrixRow] = Field(default_factory=list)


class SeedSection(SeedModel):
    key: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=100)
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    roles: list[SurveyRole] = Field(default_factory=list)
    questions: list[SeedQuestion] = Field(default_factory=list)


class SeedRule(SeedModel):
    source_question_key: str
    operator: RuleOperator
    comparison_option_key: str | None = None
    comparison_value: str | None = Field(default=None, max_length=2000)
    action: RuleAction
    target_question_key: str | None = None
    target_section_key: str | None = None

    @model_validator(mode="after")
    def exactly_one_target(self):
        if (self.target_question_key is None) == (self.target_section_key is None):
            raise ValueError("Exactly one seed rule target is required")
        return self


class QuestionnaireSeed(SeedModel):
    schema_version: int = Field(ge=1, le=1)
    seed_key: str = Field(pattern=r"^[a-z][a-z0-9_]*$", max_length=120)
    name: str = Field(min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    option_sets: dict[str, list[SeedOption]] = Field(default_factory=dict)
    sections: list[SeedSection] = Field(min_length=1)
    rules: list[SeedRule] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_seed_graph(self):
        section_keys = [section.key for section in self.sections]
        questions = [question for section in self.sections for question in section.questions]
        question_keys = [question.key for question in questions]
        codes = [question.code for question in questions if question.code]
        row_codes = [row.code for question in questions for row in question.matrix_rows]
        options = [option for question in questions for option in question.options]
        option_keys = [option.key for option in options]
        if len(section_keys) != len(set(section_keys)):
            raise ValueError("Section seed keys must be unique")
        if len(question_keys) != len(set(question_keys)):
            raise ValueError("Question seed keys must be unique")
        if len(codes + row_codes) != len(set(codes + row_codes)):
            raise ValueError("Question and matrix-row analytical codes must be unique")
        if len(option_keys) != len(set(option_keys)):
            raise ValueError("Option seed keys must be globally unique")
        question_key_set = set(question_keys)
        option_key_set = set(option_keys)
        section_key_set = set(section_keys)
        for question in questions:
            if question.option_set and question.option_set not in self.option_sets:
                raise ValueError(f"Unknown option set: {question.option_set}")
            if question.option_set and question.options:
                raise ValueError(f"Question {question.key} cannot define both option_set and options")
            if question.option_filter_source_key and question.option_filter_source_key not in question_key_set:
                raise ValueError(f"Unknown option-filter source: {question.option_filter_source_key}")
            for option in question.options:
                if option.source_option_key and option.source_option_key not in option_key_set:
                    raise ValueError(f"Unknown mapped source option: {option.source_option_key}")
        for rule in self.rules:
            if rule.source_question_key not in question_key_set:
                raise ValueError(f"Unknown rule source: {rule.source_question_key}")
            if rule.comparison_option_key and rule.comparison_option_key not in option_key_set:
                raise ValueError(f"Unknown rule option: {rule.comparison_option_key}")
            if rule.target_question_key and rule.target_question_key not in question_key_set:
                raise ValueError(f"Unknown rule question target: {rule.target_question_key}")
            if rule.target_section_key and rule.target_section_key not in section_key_set:
                raise ValueError(f"Unknown rule section target: {rule.target_section_key}")
        for name, values in self.option_sets.items():
            if not values:
                raise ValueError(f"Option set {name} cannot be empty")
            keys = [option.key for option in values]
            if len(keys) != len(set(keys)):
                raise ValueError(f"Option keys in set {name} must be unique")
        return self
