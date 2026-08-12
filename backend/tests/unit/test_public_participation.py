from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.exceptions import SurveyError
from app.db.base import Base
from app.integrations.tvet_prime_client import RespondentVerificationResult
from app.models.admin_user import AdminUser
from app.models.campaign_institution import CampaignInstitution
from app.models.draft_answer import DraftAnswer
from app.models.draft_response import DraftResponse
from app.models.institution import Institution
from app.models.participant_record import ParticipantRecord
from app.models.submitted_answer import SubmittedAnswer
from app.models.submitted_response import SubmittedResponse
from app.models.survey_question import SurveyQuestion
from app.schemas.draft import DraftAnswerInput, DraftSaveRequest
from app.schemas.question_option import QuestionOptionCreate
from app.schemas.question_rule import QuestionRuleCreate
from app.schemas.survey_question import QuestionCreate
from app.schemas.survey_section import SectionCreate
from app.services.builder_service import create_option, create_question, create_section
from app.services.campaign_institution_service import replace_campaign_institutions, set_distribution_enabled
from app.services.campaign_service import create_campaign, publish_campaign
from app.services.draft_service import save_draft
from app.services.identifier_service import classify_and_normalize_identifier, identifier_hmac
from app.services.participation_service import (
    record_verified_participant,
    select_participant_role,
    start_participation,
)
from app.services.public_definition_service import public_definition
from app.services.public_survey_service import resolve_public_survey
from app.services.rule_engine import create_rule
from app.services.submission_service import submit_response
from app.services.template_service import create_template, version_content_set
from app.services.version_service import approve_and_lock, create_version


@pytest.fixture
def db() -> Session:
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def public_campaign(db: Session):
    now = datetime.now(UTC)
    admin = AdminUser(
        email="public-admin@example.test",
        full_name="Public Survey Admin",
        password_hash="not-used",
        is_active=True,
        is_superuser=True,
    )
    institution = Institution(
        name="Pilot Technical College",
        domain="pilot.tvetprime.co.ke",
        is_active=True,
        last_seen_at=now,
        last_synced_at=now,
    )
    db.add_all([admin, institution])
    db.commit()
    template = create_template(
        db, name="Public Pilot", description="Welcome", admin_id=admin.id
    )
    create_section(
        db,
        template.id,
        SectionCreate(
            title="Experience",
            description="Tell us about your experience.",
            roles=["trainee"],
            expected_revision=template.revision,
        ),
    )
    from app.models.survey_section import SurveySection

    section = db.scalar(select(SurveySection))
    create_question(
        db,
        section.id,
        QuestionCreate(
            code="Q1",
            question_type="single_choice",
            prompt="Were you satisfied?",
            is_required=True,
            roles=["trainee"],
            expected_revision=template.revision,
        ),
    )
    question = db.scalar(select(SurveyQuestion))
    for label in ("Yes", "No"):
        create_option(
            db,
            question.id,
            QuestionOptionCreate(label=label, expected_revision=template.revision),
        )
    from app.models.question_option import QuestionOption

    no_option = db.scalar(
        select(QuestionOption).where(
            QuestionOption.question_id == question.id,
            QuestionOption.label == "No",
        )
    )
    create_question(
        db,
        section.id,
        QuestionCreate(
            code="Q2",
            question_type="long_text",
            prompt="Tell us more.",
            max_length=500,
            roles=["trainee"],
            expected_revision=template.revision,
        ),
    )
    detail_question = db.scalar(select(SurveyQuestion).where(SurveyQuestion.code == "Q2"))
    create_rule(
        db,
        question.id,
        QuestionRuleCreate(
            operator="equals",
            comparison_option_id=no_option.id,
            action="hide_question",
            target_question_id=detail_question.id,
            expected_revision=template.revision,
        ),
    )
    version = create_version(
        db,
        template.id,
        version_label="1.0",
        expected_revision=template.revision,
        admin_id=admin.id,
    )
    approve_and_lock(db, version.id, admin_id=admin.id)
    campaign = create_campaign(
        db,
        name="Published Public Pilot",
        description="Pilot",
        survey_version_id=version.id,
        opens_at=now - timedelta(minutes=1),
        closes_at=now + timedelta(days=5),
        admin_id=admin.id,
    )
    assignment = replace_campaign_institutions(
        db,
        campaign.id,
        institution_ids=[institution.id],
        expected_revision=campaign.revision,
        admin_id=admin.id,
    )
    campaign = publish_campaign(
        db,
        campaign.id,
        expected_revision=assignment.campaign.revision,
        admin_id=admin.id,
    )
    link = assignment.issued_links[0].public_url
    token = urlparse(link).path.rsplit("/", 1)[-1]
    distribution = db.scalar(select(CampaignInstitution))
    return admin, institution, campaign, distribution, question, token


def _resolution(db: Session, public_campaign):
    _, _, campaign, distribution, _, token = public_campaign
    return resolve_public_survey(
        db,
        campaign_slug=campaign.slug,
        institution_slug=distribution.institution_slug,
        public_token=token,
    )


def test_identifiers_preserve_email_and_admission_case_for_lookup_and_hmac() -> None:
    upper_email = classify_and_normalize_identifier("  User.Name@College.TEST  ")
    lower_email = classify_and_normalize_identifier("user.name@college.test")
    upper_admission = classify_and_normalize_identifier("  ABC/001x  ")
    lower_admission = classify_and_normalize_identifier("abc/001x")

    assert upper_email.value == "User.Name@College.TEST"
    assert upper_email.identifier_type == "email"
    assert upper_admission.value == "ABC/001x"
    assert upper_admission.identifier_type == "admission_number"
    common = {
        "secret": "independent-test-secret",
        "campaign_institution_id": 4,
        "institution_domain": "pilot.tvetprime.co.ke",
    }
    assert identifier_hmac(**common, identifier_type="email", normalized_identifier=upper_email.value) != identifier_hmac(
        **common, identifier_type="email", normalized_identifier=lower_email.value
    )
    assert identifier_hmac(**common, identifier_type="admission_number", normalized_identifier=upper_admission.value) != identifier_hmac(
        **common, identifier_type="admission_number", normalized_identifier=lower_admission.value
    )


def test_public_resolver_rejects_disabled_and_inactive_distribution(db: Session, public_campaign) -> None:
    admin, institution, campaign, distribution, _, _ = public_campaign
    resolution = _resolution(db, public_campaign)
    assert resolution.institution.id == institution.id
    campaign, _ = set_distribution_enabled(
        db,
        campaign.id,
        distribution.id,
        enabled=False,
        expected_revision=campaign.revision,
        admin_id=admin.id,
    )
    with pytest.raises(SurveyError) as disabled:
        _resolution(db, public_campaign)
    assert disabled.value.code == "survey_link_unavailable"
    distribution.enabled = True
    institution.is_active = False
    db.commit()
    with pytest.raises(SurveyError) as inactive:
        _resolution(db, public_campaign)
    assert inactive.value.code == "survey_link_unavailable"


def test_atomic_submission_separates_identity_and_anonymous_data(db: Session, public_campaign) -> None:
    _, _, campaign, distribution, _, token = public_campaign
    resolution = _resolution(db, public_campaign)
    content_set = version_content_set(db, resolution.version.id)
    question = db.scalar(
        select(SurveyQuestion).where(
            SurveyQuestion.content_set_id == content_set.id,
            SurveyQuestion.code == "Q1",
        )
    )
    assert question is not None
    identifier = classify_and_normalize_identifier("UpperCase.User@College.TEST")
    verification = RespondentVerificationResult.model_validate(
        {
            "verified": True,
            "institution": {
                "name": "Pilot Technical College",
                "domain": "pilot.tvetprime.co.ke",
            },
            "respondent": {
                "department": {"id": 12, "name": "Electrical Engineering"},
                "roles": ["trainee"],
            },
        }
    ).validate_contract()
    participant, raw_session = record_verified_participant(
        db, resolution, identifier=identifier, verification=verification
    )
    definition = public_definition(db, resolution, selected_role="trainee")
    assert definition.sections[0].questions[0].id == question.id
    assert "score" not in definition.sections[0].questions[0].options[0].model_dump()
    participant, draft = start_participation(
        db, resolution, raw_session=raw_session
    )
    from app.models.question_option import QuestionOption

    option_id = db.scalar(
        select(QuestionOption.id).where(QuestionOption.question_id == question.id).order_by(QuestionOption.position)
    )
    saved = save_draft(
        db,
        resolution,
        participant,
        DraftSaveRequest(
            expected_revision=draft.revision,
            last_section_id=question.section_id,
            answers=[DraftAnswerInput(question_id=question.id, value={"option_id": option_id})],
        ),
    )
    assert saved.progress.percent == 100
    resumed, replacement_session = record_verified_participant(
        db, resolution, identifier=identifier, verification=verification
    )
    assert resumed.id == participant.id
    assert resumed.status == "in_progress"
    assert replacement_session != raw_session
    assert db.scalar(select(DraftResponse)).id == draft.id
    raw_session = replacement_session
    key = str(uuid4())
    submit_response(
        db,
        campaign_slug=campaign.slug,
        institution_slug=distribution.institution_slug,
        public_token=token,
        raw_session=raw_session,
        idempotency_key=key,
    )
    db.refresh(participant)
    assert participant.status == "submitted"
    assert participant.selected_role is None
    assert participant.department_external_id is None
    assert participant.verified_at is None
    assert participant.completed_on is not None
    assert db.scalar(select(DraftResponse)) is None
    assert db.scalar(select(DraftAnswer)) is None
    submitted = db.scalar(select(SubmittedResponse))
    assert submitted is not None
    assert submitted.selected_role == "trainee"
    assert submitted.department_external_id == 12
    assert submitted.submitted_at.second == 0
    assert db.scalar(select(SubmittedAnswer)).question_id == question.id

    # A network retry with the same key is successful and cannot duplicate the response.
    submit_response(
        db,
        campaign_slug=campaign.slug,
        institution_slug=distribution.institution_slug,
        public_token=token,
        raw_session=raw_session,
        idempotency_key=key,
    )
    assert len(list(db.scalars(select(SubmittedResponse)).all())) == 1
    with pytest.raises(SurveyError) as duplicate:
        submit_response(
            db,
            campaign_slug=campaign.slug,
            institution_slug=distribution.institution_slug,
            public_token=token,
            raw_session=raw_session,
            idempotency_key=str(uuid4()),
        )
    assert duplicate.value.code == "already_submitted"


def test_multiple_roles_require_selection_and_hidden_answers_are_deleted(
    db: Session, public_campaign
) -> None:
    resolution = _resolution(db, public_campaign)
    verification = RespondentVerificationResult.model_validate(
        {
            "verified": True,
            "institution": {
                "name": "Pilot Technical College",
                "domain": "pilot.tvetprime.co.ke",
            },
            "respondent": {
                "department": None,
                "roles": ["trainer", "trainee"],
            },
        }
    ).validate_contract()
    participant, raw_session = record_verified_participant(
        db,
        resolution,
        identifier=classify_and_normalize_identifier("CASE/009"),
        verification=verification,
    )
    assert participant.status == "pending_role_selection"
    assert participant.selected_role is None
    participant = select_participant_role(
        db, resolution, raw_session=raw_session, role="trainee"
    )
    assert participant.status == "not_started"
    assert participant.allowed_roles is None
    participant, draft = start_participation(db, resolution, raw_session=raw_session)
    content_set = version_content_set(db, resolution.version.id)
    questions = {
        item.code: item
        for item in db.scalars(
            select(SurveyQuestion).where(SurveyQuestion.content_set_id == content_set.id)
        ).all()
    }
    from app.models.question_option import QuestionOption

    no_option_id = db.scalar(
        select(QuestionOption.id).where(
            QuestionOption.question_id == questions["Q1"].id,
            QuestionOption.label == "No",
        )
    )
    saved = save_draft(
        db,
        resolution,
        participant,
        DraftSaveRequest(
            expected_revision=draft.revision,
            last_section_id=questions["Q1"].section_id,
            answers=[
                DraftAnswerInput(
                    question_id=questions["Q1"].id,
                    value={"option_id": no_option_id},
                ),
                DraftAnswerInput(
                    question_id=questions["Q2"].id,
                    value={"text": "This must be removed when Q2 becomes hidden."},
                ),
            ],
        ),
    )
    assert questions["Q2"].id not in saved.visible_question_ids
    assert [answer.question_id for answer in saved.answers] == [questions["Q1"].id]
    assert db.scalar(
        select(DraftAnswer).where(DraftAnswer.question_id == questions["Q2"].id)
    ) is None


def test_anonymous_tables_have_no_identity_side_columns_or_foreign_keys() -> None:
    forbidden = {
        "participant_record_id",
        "identifier_hash",
        "session_token_hash",
        "draft_response_id",
        "submission_idempotency_hash",
        "verified_at",
    }
    for table in (SubmittedResponse.__table__, SubmittedAnswer.__table__):
        assert forbidden.isdisjoint(table.columns.keys())
        targets = {foreign_key.column.table.name for foreign_key in table.foreign_keys}
        assert "participant_records" not in targets
        assert "draft_responses" not in targets
        assert "draft_answers" not in targets

    # The identity table stores only an HMAC, never an identifier value field.
    identity_columns = set(ParticipantRecord.__table__.columns.keys())
    assert "identifier" not in identity_columns
    assert "normalized_identifier" not in identity_columns
