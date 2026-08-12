from pathlib import Path

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.admin_user import AdminUser
from app.models.matrix_row import MatrixRow
from app.models.question_option import QuestionOption
from app.models.survey_question import SurveyQuestion
from app.models.survey_section import SurveySection
from app.models.survey_template import SurveyTemplate
from app.schemas.survey_version import PreviewAnswer
from app.services.questionnaire_seed_service import seed_questionnaire
from app.services.rule_engine import evaluate_visibility
from app.services.survey_validation import validate_content_set
from app.services.template_service import editable_content_set


FIXTURE = Path(__file__).parents[2] / "app/questionnaires/tvet_prime_customer_experience_2026.json"


@pytest.fixture
def db() -> Session:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)
    with testing_session() as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def admin(db: Session) -> AdminUser:
    record = AdminUser(
        email="questionnaire-seeder@example.test",
        full_name="Questionnaire Seeder",
        password_hash="not-used",
        is_active=True,
        is_superuser=True,
    )
    db.add(record)
    db.commit()
    return record


def test_dry_run_validates_complete_questionnaire_without_writing(db: Session, admin: AdminUser) -> None:
    result = seed_questionnaire(db, fixture_path=FIXTURE, admin_id=admin.id, dry_run=True)

    assert result.action == "validated"
    assert result.section_count == 12
    assert result.question_count == 58
    assert db.scalar(select(func.count()).select_from(SurveyTemplate)) == 0


def test_seed_is_complete_idempotent_and_role_aware(db: Session, admin: AdminUser) -> None:
    result = seed_questionnaire(db, fixture_path=FIXTURE, admin_id=admin.id)
    template = db.get(SurveyTemplate, result.template_id)
    content_set = editable_content_set(db, template.id)

    assert result.action == "created"
    assert template.status == "draft"
    assert db.scalar(select(func.count()).select_from(SurveySection).where(SurveySection.content_set_id == content_set.id)) == 12
    assert db.scalar(select(func.count()).select_from(SurveyQuestion).where(SurveyQuestion.content_set_id == content_set.id)) == 58
    assert db.scalar(select(func.count()).select_from(MatrixRow).where(MatrixRow.content_set_id == content_set.id)) == 151
    validation = validate_content_set(db, content_set.id)
    assert validation.valid, validation.errors

    unchanged = seed_questionnaire(db, fixture_path=FIXTURE, admin_id=admin.id)
    assert unchanged.action == "unchanged"
    assert unchanged.template_id == template.id

    questions = {question.code: question for question in db.scalars(select(SurveyQuestion).where(SurveyQuestion.content_set_id == content_set.id)).all() if question.code}
    g1_yes = db.scalar(select(QuestionOption).where(QuestionOption.question_id == questions["G1"].id, QuestionOption.label == "Yes"))
    g2_never = db.scalar(select(QuestionOption).where(QuestionOption.question_id == questions["G2"].id, QuestionOption.label == "Never"))
    g2_previous = db.scalar(select(QuestionOption).where(QuestionOption.question_id == questions["G2"].id, QuestionOption.label == "During the previous academic term"))

    never_trained = evaluate_visibility(
        db,
        content_set.id,
        role="trainer",
        answers=[
            PreviewAnswer(question_id=questions["G1"].id, option_ids=[g1_yes.id]),
            PreviewAnswer(question_id=questions["G2"].id, option_ids=[g2_never.id]),
        ],
    )
    assert questions["G1_SUPPORT"].id in never_trained.visible_question_ids
    assert questions["G2_TRAINING"].id not in never_trained.visible_question_ids
    assert questions["C_TRAINER"].id in never_trained.visible_question_ids
    assert questions["C_HOD"].id not in never_trained.visible_question_ids

    previously_trained = evaluate_visibility(
        db,
        content_set.id,
        role="trainer",
        answers=[PreviewAnswer(question_id=questions["G2"].id, option_ids=[g2_previous.id])],
    )
    assert questions["G2_TRAINING"].id in previously_trained.visible_question_ids
