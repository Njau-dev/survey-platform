import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.exceptions import SurveyError
from app.db.base import Base
from app.models.admin_user import AdminUser
from app.models.question_option import QuestionOption
from app.models.survey_content_set import SurveyContentSet
from app.models.survey_question import SurveyQuestion
from app.models.survey_section import SurveySection
from app.schemas.question_option import QuestionOptionCreate
from app.schemas.question_rule import QuestionRuleCreate
from app.schemas.survey_question import QuestionCreate, QuestionUpdate
from app.schemas.survey_section import SectionCreate
from app.schemas.survey_version import PreviewAnswer
from app.services.builder_service import create_option, create_question, create_section, update_question
from app.services.rule_engine import create_rule, evaluate_visibility
from app.services.survey_validation import validate_content_set
from app.services.template_service import create_template, editable_content_set, version_content_set
from app.services.version_service import approve_and_lock, create_version, delete_version, list_versions, read_version


@pytest.fixture
def db() -> Session:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    testing_session = sessionmaker(bind=engine, expire_on_commit=False)
    with testing_session() as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


def _admin(db: Session) -> AdminUser:
    admin = AdminUser(
        email="builder@example.test",
        full_name="Builder Admin",
        password_hash="not-used",
        is_active=True,
        is_superuser=True,
    )
    db.add(admin)
    db.commit()
    return admin


def _build_valid_template(db: Session):
    admin = _admin(db)
    template = create_template(
        db,
        name="Pilot Customer Experience Questionnaire",
        description="May–August 2026",
        admin_id=admin.id,
    )
    create_section(
        db,
        template.id,
        SectionCreate(
            title="Institution profile",
            roles=["system_administrator", "trainee"],
            expected_revision=template.revision,
        ),
    )
    section = db.scalar(select(SurveySection))

    create_question(
        db,
        section.id,
        QuestionCreate(
            code="I1",
            question_type="multiple_choice",
            prompt="Which programme families apply?",
            min_choices=1,
            max_choices=2,
            roles=["trainee"],
            expected_revision=template.revision,
        ),
    )
    source = db.scalar(select(SurveyQuestion).where(SurveyQuestion.code == "I1"))
    for label in ("Engineering", "Business"):
        create_option(
            db,
            source.id,
            QuestionOptionCreate(label=label, expected_revision=template.revision),
        )
    source_options = list(
        db.scalars(select(QuestionOption).where(QuestionOption.question_id == source.id).order_by(QuestionOption.position))
    )

    create_question(
        db,
        section.id,
        QuestionCreate(
            code="I2",
            question_type="single_choice",
            prompt="Select the programme that best applies.",
            option_filter_source_question_id=source.id,
            roles=["trainee"],
            expected_revision=template.revision,
        ),
    )
    target = db.scalar(select(SurveyQuestion).where(SurveyQuestion.code == "I2"))
    for label, source_option in zip(("Electrical", "Accounting"), source_options, strict=True):
        create_option(
            db,
            target.id,
            QuestionOptionCreate(
                label=label,
                source_option_id=source_option.id,
                expected_revision=template.revision,
            ),
        )
    return admin, template, source, target, source_options


def test_dependent_options_rules_and_role_preview(db: Session) -> None:
    _, template, source, target, source_options = _build_valid_template(db)
    target_options = list(
        db.scalars(select(QuestionOption).where(QuestionOption.question_id == target.id).order_by(QuestionOption.position))
    )
    content_set = editable_content_set(db, template.id)

    validation = validate_content_set(db, content_set.id)
    assert validation.valid, validation.errors

    preview = evaluate_visibility(
        db,
        content_set.id,
        role="trainee",
        answers=[PreviewAnswer(question_id=source.id, option_ids=[source_options[0].id])],
    )
    assert preview.available_option_ids[target.id] == [target_options[0].id]
    assert target.id in preview.visible_question_ids

    create_rule(
        db,
        source.id,
        QuestionRuleCreate(
            operator="contains",
            comparison_option_id=source_options[0].id,
            action="hide_question",
            target_question_id=target.id,
            expected_revision=template.revision,
        ),
    )
    hidden = evaluate_visibility(
        db,
        content_set.id,
        role="trainee",
        answers=[PreviewAnswer(question_id=source.id, option_ids=[source_options[0].id])],
    )
    assert target.id not in hidden.visible_question_ids


def test_matrix_question_cannot_be_a_rule_source(db: Session) -> None:
    _, template, _, target, _ = _build_valid_template(db)
    section = db.scalar(select(SurveySection))
    create_question(
        db,
        section.id,
        QuestionCreate(
            code="M1",
            question_type="matrix",
            prompt="Rate each service.",
            scale_kind="agreement",
            expected_revision=template.revision,
        ),
    )
    matrix = db.scalar(select(SurveyQuestion).where(SurveyQuestion.code == "M1"))

    with pytest.raises(SurveyError) as caught:
        create_rule(
            db,
            matrix.id,
            QuestionRuleCreate(
                operator="is_answered",
                action="show_question",
                target_question_id=target.id,
                expected_revision=template.revision,
            ),
        )
    assert caught.value.code == "rule_invalid"
    assert caught.value.details[0]["code"] == "rule_source_type_invalid"


def test_locking_new_version_supersedes_prior_version_and_snapshots_are_immutable(db: Session) -> None:
    admin, template, _, _, _ = _build_valid_template(db)

    first = create_version(
        db,
        template.id,
        version_label="1.0",
        expected_revision=template.revision,
        admin_id=admin.id,
    )
    approve_and_lock(db, first.id, admin_id=admin.id)
    second = create_version(
        db,
        template.id,
        version_label="1.1",
        expected_revision=template.revision,
        admin_id=admin.id,
    )
    approve_and_lock(db, second.id, admin_id=admin.id)

    db.refresh(first)
    db.refresh(second)
    db.refresh(template)
    assert first.status == "superseded"
    assert second.status == "locked"
    assert template.current_locked_version_id == second.id
    assert [item.id for item in list_versions(db, selectable_only=True)] == [second.id]

    template.description = "Changed after versioning"
    db.commit()
    _, historical_definition = read_version(db, first.id)
    assert historical_definition.description == "May–August 2026"

    with pytest.raises(SurveyError) as delete_error:
        delete_version(db, first.id)
    assert delete_error.value.code == "version_immutable"

    snapshot_set: SurveyContentSet = version_content_set(db, first.id)
    snapshot_question = db.scalar(
        select(SurveyQuestion).where(SurveyQuestion.content_set_id == snapshot_set.id).limit(1)
    )
    with pytest.raises(SurveyError) as edit_error:
        update_question(
            db,
            snapshot_question.id,
            QuestionUpdate(prompt="Attempted mutation", expected_revision=template.revision),
        )
    assert edit_error.value.code == "version_immutable"
