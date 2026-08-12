from enum import StrEnum
import re


class SurveyRole(StrEnum):
    SYSTEM_ADMINISTRATOR = "system_administrator"
    DEPUTY_PRINCIPAL_ACADEMICS = "deputy_principal_academics"
    HOD = "hod"
    TRAINER = "trainer"
    QUALITY_ASSURANCE_OFFICER = "quality_assurance_officer"
    ASSESSMENT_OFFICER = "assessment_officer"
    TRAINEE = "trainee"


class TemplateStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    RETIRED = "retired"


class VersionStatus(StrEnum):
    DRAFT = "draft"
    LOCKED = "locked"
    SUPERSEDED = "superseded"


class CampaignStatus(StrEnum):
    DRAFT = "draft"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    PAUSED = "paused"
    CLOSED = "closed"
    ARCHIVED = "archived"


class ParticipantStatus(StrEnum):
    PENDING_ROLE_SELECTION = "pending_role_selection"
    NOT_STARTED = "not_started"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"


class IdentifierType(StrEnum):
    EMAIL = "email"
    ADMISSION_NUMBER = "admission_number"


class QuestionType(StrEnum):
    INFORMATION_BLOCK = "information_block"
    SINGLE_CHOICE = "single_choice"
    MULTIPLE_CHOICE = "multiple_choice"
    SHORT_TEXT = "short_text"
    LONG_TEXT = "long_text"
    RATING_SCALE = "rating_scale"
    AGREEMENT_SCALE = "agreement_scale"
    SATISFACTION_SCALE = "satisfaction_scale"
    EASE_SCALE = "ease_scale"
    FREQUENCY_SCALE = "frequency_scale"
    LIKELIHOOD_SCALE = "likelihood_scale"
    MATRIX = "matrix"


class ScaleKind(StrEnum):
    AGREEMENT = "agreement"
    SATISFACTION = "satisfaction"
    EASE = "ease"
    FREQUENCY = "frequency"
    LIKELIHOOD = "likelihood"
    CUSTOM = "custom"


class RuleOperator(StrEnum):
    EQUALS = "equals"
    DOES_NOT_EQUAL = "does_not_equal"
    CONTAINS = "contains"
    DOES_NOT_CONTAIN = "does_not_contain"
    IS_ANSWERED = "is_answered"
    IS_NOT_ANSWERED = "is_not_answered"


class RuleAction(StrEnum):
    SHOW_QUESTION = "show_question"
    HIDE_QUESTION = "hide_question"
    SHOW_SECTION = "show_section"
    HIDE_SECTION = "hide_section"


SUPPORTED_ROLES = tuple(role.value for role in SurveyRole)
SEMANTIC_VERSION_PATTERN = re.compile(r"^(0|[1-9]\d{0,5})\.(0|[1-9]\d{0,5})$")
QUESTION_CODE_PATTERN = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*$")

SCALE_OPTIONS: dict[str, tuple[str, ...]] = {
    ScaleKind.AGREEMENT: (
        "Strongly disagree", "Disagree", "Neutral", "Agree", "Strongly agree"
    ),
    ScaleKind.SATISFACTION: (
        "Very dissatisfied", "Dissatisfied", "Neutral", "Satisfied", "Very satisfied"
    ),
    ScaleKind.EASE: (
        "Very difficult", "Difficult", "Neither difficult nor easy", "Easy", "Very easy"
    ),
    ScaleKind.FREQUENCY: (
        "Never", "Rarely", "Occasionally", "Frequently", "Almost always"
    ),
    ScaleKind.LIKELIHOOD: (
        "Very unlikely", "Unlikely", "Neutral", "Likely", "Very likely"
    ),
}

MAX_SECTIONS = 30
MAX_QUESTIONS_PER_SECTION = 100
MAX_OPTIONS_PER_QUESTION = 30
MAX_MATRIX_ROWS = 50
MAX_RULES = 200
