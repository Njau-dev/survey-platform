from datetime import UTC, datetime, timedelta
import logging
from pathlib import Path
import re
from types import SimpleNamespace
from urllib.parse import urlparse

import pytest
from fastapi import Response
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.exceptions import SurveyError
from app.api.v1.admin.campaign_institutions import (
    campaign_institution_regenerate,
    campaign_institutions,
    campaign_institutions_replace,
)
from app.core.config import settings
from app.db.base import Base
from app.models.admin_user import AdminUser
from app.models.campaign_institution import CampaignInstitution
from app.models.institution import Institution
from app.schemas.campaign_institution import CampaignInstitutionSet, LinkRegenerateRequest
from app.schemas.survey_campaign import CampaignUpdate
from app.services.campaign_institution_service import (
    regenerate_distribution_link,
    replace_campaign_institutions,
    set_distribution_enabled,
)
from app.services.campaign_service import (
    archive_campaign,
    campaign_read,
    close_campaign,
    create_campaign,
    effective_campaign_status,
    pause_campaign,
    publish_campaign,
    resume_campaign,
    update_campaign,
    validate_campaign,
)
from app.services.questionnaire_seed_service import seed_questionnaire
from app.services.version_service import approve_and_lock, create_version
from app.utils.tokens import decrypt_public_token, hash_public_token


QUESTIONNAIRE_FIXTURE = Path(__file__).parents[2] / "app/questionnaires/tvet_prime_customer_experience_2026.json"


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
def prepared(db: Session):
    now = datetime.now(UTC)
    admin = AdminUser(
        email="campaigns@example.test",
        full_name="Campaign Administrator",
        password_hash="not-used",
        is_active=True,
        is_superuser=True,
    )
    db.add(admin)
    db.flush()
    institutions = [
        Institution(
            name="Pilot College",
            domain="pilot.tvetprime.co.ke",
            is_active=True,
            last_seen_at=now,
            last_synced_at=now,
        ),
        Institution(
            name="Second College",
            domain="second.tvetprime.co.ke",
            is_active=True,
            last_seen_at=now,
            last_synced_at=now,
        ),
    ]
    db.add_all(institutions)
    db.commit()
    seed = seed_questionnaire(db, fixture_path=QUESTIONNAIRE_FIXTURE, admin_id=admin.id)
    version = create_version(
        db,
        seed.template_id,
        version_label="1.0",
        expected_revision=seed.revision,
        admin_id=admin.id,
    )
    approve_and_lock(db, version.id, admin_id=admin.id)
    return admin, version, institutions


def _campaign(db: Session, prepared, *, future: bool = True):
    admin, version, institutions = prepared
    now = datetime.now(UTC)
    campaign = create_campaign(
        db,
        name="May–August 2026 Customer Experience Campaign",
        description="Pilot",
        survey_version_id=version.id,
        opens_at=now + timedelta(days=1) if future else now - timedelta(minutes=1),
        closes_at=now + timedelta(days=30),
        admin_id=admin.id,
    )
    assigned = replace_campaign_institutions(
        db,
        campaign.id,
        institution_ids=[institutions[0].id, institutions[1].id],
        expected_revision=campaign.revision,
        admin_id=admin.id,
    )
    return admin, version, institutions, assigned.campaign, assigned.issued_links


def test_encrypted_links_hashes_snapshots_and_atomic_membership(db: Session, prepared) -> None:
    admin, _, institutions, campaign, issued = _campaign(db, prepared)
    records = list(db.scalars(select(CampaignInstitution).order_by(CampaignInstitution.id)).all())

    assert campaign.revision == 2
    assert len(issued) == 2
    assert len({item.public_url for item in issued}) == 2
    assert all(len(record.public_token_hash) == 64 for record in records)
    assert all(record.public_token_hash not in item.public_url for record, item in zip(records, issued, strict=True))
    assert all(record.public_token_ciphertext for record in records)
    for record, link in zip(records, issued, strict=True):
        raw_token = urlparse(link.public_url).path.rsplit("/", 1)[-1]
        assert len(raw_token) >= 43
        assert re.fullmatch(r"[A-Za-z0-9_-]+", raw_token)
        assert hash_public_token(raw_token) == record.public_token_hash
        assert decrypt_public_token(
            record.public_token_ciphertext or "", app_secret=settings.app_secret_key
        ) == raw_token
        assert raw_token not in (record.public_token_ciphertext or "")

    institutions[0].name = "Renamed Upstream College"
    institutions[0].domain = "renamed.tvetprime.co.ke"
    db.commit()
    db.refresh(records[0])
    assert records[0].institution_name_snapshot == "Pilot College"
    assert records[0].institution_domain_snapshot == "pilot.tvetprime.co.ke"

    unchanged = replace_campaign_institutions(
        db,
        campaign.id,
        institution_ids=[item.id for item in institutions],
        expected_revision=campaign.revision,
        admin_id=admin.id,
    )
    assert unchanged.campaign.revision == 3
    assert unchanged.issued_links == []
    with pytest.raises(SurveyError) as stale:
        replace_campaign_institutions(
            db,
            campaign.id,
            institution_ids=[],
            expected_revision=2,
            admin_id=admin.id,
        )
    assert stale.value.code == "stale_campaign_revision"


def test_admin_link_routes_persist_urls_and_hide_internal_token_fields(
    db: Session, prepared, caplog: pytest.LogCaptureFixture
) -> None:
    admin, version, institutions = prepared
    now = datetime.now(UTC)
    campaign = create_campaign(
        db,
        name="Route security campaign",
        description=None,
        survey_version_id=version.id,
        opens_at=now,
        closes_at=now + timedelta(days=2),
        admin_id=admin.id,
    )
    request = SimpleNamespace(state=SimpleNamespace(request_id="test-request"))
    response = Response()
    service_logger = logging.getLogger("app.services.campaign_institution_service")
    previous_propagate = service_logger.propagate
    service_logger.propagate = True
    try:
        with caplog.at_level(logging.INFO):
            assigned = campaign_institutions_replace(
                campaign.id,
                CampaignInstitutionSet(
                    institution_ids=[institutions[0].id],
                    expected_revision=campaign.revision,
                ),
                request,
                response,
                admin,
                db,
            )
    finally:
        service_logger.propagate = previous_propagate
    assert response.headers["cache-control"] == "no-store"
    serialized = assigned.model_dump_json()
    assert "public_token_hash" not in serialized
    assert "public_token_ciphertext" not in serialized
    assert assigned.data.issued_links[0].public_url in serialized
    original_url = assigned.data.campaign.institutions[0].public_url
    assert original_url == assigned.data.issued_links[0].public_url
    raw_token = original_url.rsplit("/", 1)[-1]
    record = db.get(CampaignInstitution, assigned.data.campaign.institutions[0].id)
    assert record is not None
    assert raw_token not in caplog.text
    assert original_url not in caplog.text
    assert record.public_token_hash not in caplog.text
    assert (record.public_token_ciphertext or "") not in caplog.text

    first_get_response = Response()
    first_get = campaign_institutions(
        campaign.id, request, first_get_response, db
    )
    second_get_response = Response()
    second_get = campaign_institutions(
        campaign.id, request, second_get_response, db
    )
    assert first_get_response.headers["cache-control"] == "no-store"
    assert first_get.data.institutions[0].public_url == original_url
    assert second_get.data.institutions[0].public_url == original_url
    assert campaign_read(db, campaign.id).institutions[0].public_url is None

    db.expire_all()
    with Session(db.get_bind(), expire_on_commit=False) as reloaded_db:
        after_reload = campaign_read(
            reloaded_db, campaign.id, include_public_urls=True
        )
        assert after_reload.institutions[0].public_url == original_url

    regenerated_response = Response()
    distribution_id = assigned.data.campaign.institutions[0].id
    regenerated = campaign_institution_regenerate(
        campaign.id,
        distribution_id,
        LinkRegenerateRequest(expected_revision=assigned.data.campaign.revision),
        request,
        regenerated_response,
        admin,
        db,
    )
    assert regenerated_response.headers["cache-control"] == "no-store"
    assert regenerated.data.issued_link.public_url != assigned.data.issued_links[0].public_url
    assert "public_token_hash" not in regenerated.model_dump_json()
    assert "public_token_ciphertext" not in regenerated.model_dump_json()
    after_regeneration = campaign_read(
        db, campaign.id, include_public_urls=True
    )
    assert (
        after_regeneration.institutions[0].public_url
        == regenerated.data.issued_link.public_url
    )


def test_publish_schedules_and_freezes_version_and_membership(db: Session, prepared) -> None:
    admin, _, institutions, campaign, _ = _campaign(db, prepared)
    validation = validate_campaign(db, campaign.id)
    assert validation.valid, validation.errors

    published = publish_campaign(
        db,
        campaign.id,
        expected_revision=campaign.revision,
        admin_id=admin.id,
    )
    assert published.status == "scheduled"
    assert published.published_at is not None
    assert published.revision == 3
    assert effective_campaign_status(published, now=published.opens_at - timedelta(seconds=1)).value == "scheduled"
    assert effective_campaign_status(published, now=published.opens_at + timedelta(seconds=1)).value == "published"
    assert effective_campaign_status(published, now=published.closes_at + timedelta(seconds=1)).value == "closed"

    with pytest.raises(SurveyError) as frozen_membership:
        replace_campaign_institutions(
            db,
            published.id,
            institution_ids=[institutions[0].id],
            expected_revision=published.revision,
            admin_id=admin.id,
        )
    assert frozen_membership.value.code == "campaign_membership_frozen"

    with pytest.raises(SurveyError) as frozen_version:
        update_campaign(
            db,
            published.id,
            CampaignUpdate(survey_version_id=published.survey_version_id, expected_revision=published.revision),
            admin_id=admin.id,
        )
    assert frozen_version.value.code == "campaign_version_frozen"


def test_legacy_hash_only_distribution_requires_one_regeneration(
    db: Session, prepared
) -> None:
    admin, _, _, campaign, _ = _campaign(db, prepared)
    distribution = db.scalar(
        select(CampaignInstitution).where(
            CampaignInstitution.campaign_id == campaign.id
        )
    )
    distribution.public_token_ciphertext = None
    db.commit()

    assert campaign_read(
        db, campaign.id, include_public_urls=True
    ).institutions[0].public_url is None
    validation_codes = {
        issue["code"] for issue in validate_campaign(db, campaign.id).errors
    }
    assert "campaign_distribution_token_unavailable" in validation_codes

    previous_revision = campaign.revision
    regenerated = regenerate_distribution_link(
        db,
        campaign.id,
        distribution.id,
        expected_revision=campaign.revision,
        admin_id=admin.id,
    )
    assert regenerated.campaign.revision == previous_revision + 1
    assert regenerated.distribution.public_token_ciphertext
    assert campaign_read(
        db, campaign.id, include_public_urls=True
    ).institutions[0].public_url == regenerated.issued_link.public_url


def test_immediate_lifecycle_disable_regenerate_close_and_archive(db: Session, prepared) -> None:
    admin, _, _, campaign, _ = _campaign(db, prepared, future=False)
    campaign = publish_campaign(db, campaign.id, expected_revision=campaign.revision, admin_id=admin.id)
    assert campaign.status == "published"
    distribution = db.scalar(select(CampaignInstitution).where(CampaignInstitution.campaign_id == campaign.id))
    original_url = campaign_read(
        db, campaign.id, include_public_urls=True
    ).institutions[0].public_url
    original_hash = distribution.public_token_hash
    revision_before_disable = campaign.revision

    campaign, distribution = set_distribution_enabled(
        db, campaign.id, distribution.id, enabled=False,
        expected_revision=campaign.revision, admin_id=admin.id,
    )
    assert not distribution.enabled
    assert campaign.revision == revision_before_disable + 1
    assert campaign_read(
        db, campaign.id, include_public_urls=True
    ).institutions[0].public_url == original_url
    revision_before_enable = campaign.revision
    campaign, distribution = set_distribution_enabled(
        db, campaign.id, distribution.id, enabled=True,
        expected_revision=campaign.revision, admin_id=admin.id,
    )
    assert campaign.revision == revision_before_enable + 1
    assert distribution.public_token_hash == original_hash
    assert campaign_read(
        db, campaign.id, include_public_urls=True
    ).institutions[0].public_url == original_url
    old_hash = distribution.public_token_hash
    regenerated = regenerate_distribution_link(
        db, campaign.id, distribution.id,
        expected_revision=campaign.revision, admin_id=admin.id,
    )
    assert regenerated.distribution.public_token_hash != old_hash
    assert regenerated.distribution.public_token_hash not in regenerated.issued_link.public_url

    campaign = pause_campaign(
        db, campaign.id, expected_revision=regenerated.campaign.revision, admin_id=admin.id
    )
    assert campaign.status == "paused"
    campaign = resume_campaign(db, campaign.id, expected_revision=campaign.revision, admin_id=admin.id)
    assert campaign.status == "published"
    campaign = close_campaign(db, campaign.id, expected_revision=campaign.revision, admin_id=admin.id)
    assert campaign.status == "closed"
    with pytest.raises(SurveyError) as closed_link:
        regenerate_distribution_link(
            db, campaign.id, distribution.id,
            expected_revision=campaign.revision, admin_id=admin.id,
        )
    assert closed_link.value.code == "campaign_distribution_read_only"
    campaign = archive_campaign(db, campaign.id, expected_revision=campaign.revision, admin_id=admin.id)
    assert campaign.status == "archived"
    with pytest.raises(SurveyError) as reopen:
        resume_campaign(db, campaign.id, expected_revision=campaign.revision, admin_id=admin.id)
    assert reopen.value.code == "campaign_transition_invalid"


def test_publish_validation_rejects_missing_dates_institutions_and_inactive_assignment(db: Session, prepared) -> None:
    admin, version, institutions = prepared
    campaign = create_campaign(
        db,
        name="Incomplete campaign",
        description=None,
        survey_version_id=version.id,
        opens_at=None,
        closes_at=None,
        admin_id=admin.id,
    )
    result = validate_campaign(db, campaign.id)
    assert {item["code"] for item in result.errors} >= {"campaign_dates_required", "campaign_has_no_institutions"}

    now = datetime.now(UTC)
    campaign = update_campaign(
        db,
        campaign.id,
        CampaignUpdate(
            opens_at=now,
            closes_at=now + timedelta(days=2),
            expected_revision=campaign.revision,
        ),
        admin_id=admin.id,
    )
    assignment = replace_campaign_institutions(
        db,
        campaign.id,
        institution_ids=[institutions[0].id],
        expected_revision=campaign.revision,
        admin_id=admin.id,
    )
    institutions[0].is_active = False
    db.commit()
    result = validate_campaign(db, assignment.campaign.id)
    assert "campaign_institution_inactive" in {item["code"] for item in result.errors}
