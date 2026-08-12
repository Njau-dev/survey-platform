# Import each SQLAlchemy model here as it is implemented. Alembic imports this package before
# reading Base.metadata, which makes autogenerate discover every registered table.
from app.models.admin_user import AdminUser
from app.models.audit_log import AuditLog
from app.models.campaign_institution import CampaignInstitution
from app.models.department import Department
from app.models.draft_answer import DraftAnswer
from app.models.draft_response import DraftResponse
from app.models.institution import Institution
from app.models.matrix_row import MatrixRow
from app.models.question_option import QuestionOption
from app.models.question_role_visibility import QuestionRoleVisibility
from app.models.question_rule import QuestionRule
from app.models.participant_record import ParticipantRecord
from app.models.section_role_visibility import SectionRoleVisibility
from app.models.survey_content_set import SurveyContentSet
from app.models.survey_campaign import SurveyCampaign
from app.models.survey_question import SurveyQuestion
from app.models.survey_section import SurveySection
from app.models.survey_template import SurveyTemplate
from app.models.survey_version import SurveyVersion
from app.models.submitted_answer import SubmittedAnswer
from app.models.submitted_response import SubmittedResponse

__all__ = [
    "AdminUser",
    "AuditLog",
    "CampaignInstitution",
    "Department",
    "DraftAnswer",
    "DraftResponse",
    "Institution",
    "MatrixRow",
    "QuestionOption",
    "QuestionRoleVisibility",
    "QuestionRule",
    "ParticipantRecord",
    "SectionRoleVisibility",
    "SurveyContentSet",
    "SurveyCampaign",
    "SurveyQuestion",
    "SurveySection",
    "SurveyTemplate",
    "SurveyVersion",
    "SubmittedAnswer",
    "SubmittedResponse",
]
