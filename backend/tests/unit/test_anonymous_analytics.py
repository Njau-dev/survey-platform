from datetime import UTC, datetime, timedelta
import inspect
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.exceptions import SurveyError
from app.db.base import Base
from app.models.admin_user import AdminUser
from app.models.campaign_institution import CampaignInstitution
from app.models.institution import Institution
from app.models.matrix_row import MatrixRow
from app.models.question_option import QuestionOption
from app.models.submitted_answer import SubmittedAnswer
from app.models.submitted_response import SubmittedResponse
from app.models.survey_content_set import SurveyContentSet
from app.models.survey_question import SurveyQuestion
from app.services import analytics_service, export_service
from app.services.analytics_service import AnalyticsFilters, overview, safe_count, suppress_buckets
from app.services.campaign_institution_service import replace_campaign_institutions
from app.services.campaign_service import create_campaign
from app.services.export_service import build_response_csv, protect_csv_cell
from app.services.questionnaire_seed_service import seed_questionnaire
from app.services.version_service import approve_and_lock, create_version


QUESTIONNAIRE_FIXTURE = Path(__file__).parents[2] / "app/questionnaires/tvet_prime_customer_experience_2026.json"


@pytest.fixture
def db() -> Session:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as session:
        yield session
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def analytics_campaign(db: Session):
    now = datetime.now(UTC)
    admin = AdminUser(
        email="analytics@example.test",
        full_name="Analytics Administrator",
        password_hash="not-used",
        is_active=True,
        is_superuser=True,
    )
    institution = Institution(
        name="Anonymous Pilot College",
        domain="analytics.tvetprime.co.ke",
        is_active=True,
        last_seen_at=now,
        last_synced_at=now,
    )
    db.add_all([admin, institution])
    db.commit()
    seeded = seed_questionnaire(db, fixture_path=QUESTIONNAIRE_FIXTURE, admin_id=admin.id)
    version = create_version(
        db,
        seeded.template_id,
        version_label="1.0",
        expected_revision=seeded.revision,
        admin_id=admin.id,
    )
    approve_and_lock(db, version.id, admin_id=admin.id)
    campaign = create_campaign(
        db,
        name="Anonymous analytics pilot",
        description="Pilot reporting",
        survey_version_id=version.id,
        opens_at=now - timedelta(days=1),
        closes_at=now + timedelta(days=30),
        admin_id=admin.id,
    )
    replace_campaign_institutions(
        db,
        campaign.id,
        institution_ids=[institution.id],
        expected_revision=campaign.revision,
        admin_id=admin.id,
    )
    distribution = db.scalar(
        select(CampaignInstitution).where(CampaignInstitution.campaign_id == campaign.id)
    )
    assert distribution is not None
    return campaign, version, distribution


def _add_responses(db: Session, prepared, count: int, *, split_department: bool = False) -> None:
    campaign, version, distribution = prepared
    content_set_id = db.scalar(
        select(SurveyContentSet.id).where(SurveyContentSet.survey_version_id == version.id)
    )
    questions = {
        item.code: item
        for item in db.scalars(
            select(SurveyQuestion).where(
                SurveyQuestion.content_set_id == content_set_id,
                SurveyQuestion.code.in_(["B1", "B2", "B5", "F_PERFORMANCE"]),
            )
        ).all()
    }
    scored_options = {
        code: db.scalar(
            select(QuestionOption).where(
                QuestionOption.question_id == question.id,
                QuestionOption.score == 4,
            )
        )
        for code, question in questions.items()
    }
    availability = db.scalar(
        select(MatrixRow).where(
            MatrixRow.question_id == questions["F_PERFORMANCE"].id,
            MatrixRow.code == "F_AVAILABILITY",
        )
    )
    assert availability is not None
    for index in range(count):
        secondary = split_department and index == count - 1
        response = SubmittedResponse(
            campaign_id=campaign.id,
            campaign_institution_id=distribution.id,
            survey_version_id=version.id,
            selected_role="trainer",
            department_external_id=22 if secondary else 11,
            department_name_snapshot="Small Department" if secondary else "Main Department",
            submitted_at=datetime.now(UTC) - timedelta(days=index % 2),
        )
        db.add(response)
        db.flush()
        for code in ("B1", "B2", "B5"):
            option = scored_options[code]
            assert option is not None
            db.add(
                SubmittedAnswer(
                    submitted_response_id=response.id,
                    question_id=questions[code].id,
                    value_json={"option_id": option.id},
                )
            )
        matrix_option = scored_options["F_PERFORMANCE"]
        assert matrix_option is not None
        db.add(
            SubmittedAnswer(
                submitted_response_id=response.id,
                question_id=questions["F_PERFORMANCE"].id,
                value_json={"matrix": [{"row_id": availability.id, "option_id": matrix_option.id}]},
            )
        )
    db.commit()


def test_small_count_and_complementary_suppression_never_retain_hidden_values(monkeypatch) -> None:
    monkeypatch.setattr(analytics_service.settings, "analytics_min_group_size", 5)
    assert safe_count(0)["count"] == 0
    assert safe_count(4) == {
        "count": None,
        "suppressed": True,
        "suppression_threshold": 5,
        "display": "Fewer than 5 responses",
    }
    buckets, hidden = suppress_buckets(
        [
            {"key": "small", "_count": 2},
            {"key": "large", "_count": 8},
            {"key": "zero", "_count": 0},
        ]
    )
    assert hidden is True
    assert [(item["key"], item["count"]) for item in buckets] == [
        ("small", None),
        ("large", None),
        ("zero", 0),
    ]
    assert all("_count" not in item for item in buckets)


def test_overview_exposes_only_exact_campaign_total_below_threshold(
    db: Session, analytics_campaign
) -> None:
    _add_responses(db, analytics_campaign, 4)
    data = overview(db, analytics_campaign[0].id, AnalyticsFilters())
    assert data["total_responses"] == 4
    assert data["response_count"] == 4
    assert data["suppressed"] is False
    assert data["kpis"] is not None
    assert data["submissions_by_day"] is not None


def test_overview_uses_persisted_scores_when_safe(db: Session, analytics_campaign) -> None:
    _add_responses(db, analytics_campaign, 5)
    data = overview(db, analytics_campaign[0].id, AnalyticsFilters())
    assert data["total_responses"] == 5
    assert data["response_count"] == 5
    assert {item["code"]: item["average"] for item in data["kpis"]} == {
        "B1": 4.0,
        "B2": 4.0,
        "B5": 4.0,
        "F_AVAILABILITY": 4.0,
    }


def test_csv_privacy_preflight_and_formula_protection(db: Session, analytics_campaign) -> None:
    _add_responses(db, analytics_campaign, 5, split_department=True)
    with pytest.raises(SurveyError) as blocked:
        build_response_csv(db, analytics_campaign[0].id, include_free_text=False)
    assert blocked.value.code == "export_privacy_threshold_not_met"
    assert blocked.value.status_code == 409
    assert protect_csv_cell("  =2+2") == "'  =2+2"
    assert protect_csv_cell("\t@command") == "'\t@command"
    assert protect_csv_cell("safe\x00text") == "safetext"


def test_safe_csv_stream_contains_no_internal_response_id(db: Session, analytics_campaign) -> None:
    _add_responses(db, analytics_campaign, 5)
    filename, stream = build_response_csv(
        db, analytics_campaign[0].id, include_free_text=False
    )
    content = b"".join(stream).decode("utf-8-sig")
    header = content.splitlines()[0]
    assert filename == "anonymous-analytics-pilot-responses.csv"
    assert header.startswith("CAMPAIGN,INSTITUTION,SURVEY_VERSION,ROLE,DEPARTMENT,SUBMITTED_DATE")
    assert "SUBMITTED_RESPONSE_ID" not in header
    assert "PARTICIPANT" not in header
    assert "B1" in header
    assert "F_AVAILABILITY" in header


def test_day6_services_do_not_import_identity_side_models() -> None:
    source = inspect.getsource(analytics_service) + inspect.getsource(export_service)
    forbidden = ("participant_record", "draft_response", "draft_answer", "tvet_prime_client")
    assert not any(value in source.casefold() for value in forbidden)
