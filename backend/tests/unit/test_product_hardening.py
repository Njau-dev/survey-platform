from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import HTTPException, Response
from jose import jwt
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.requests import Request

from app.api.deps import get_current_admin_user, require_admin_mutation_origin
from app.api.v1.admin.auth import refresh
from app.core.config import settings
from app.core.exceptions import SurveyError
from app.core.security import hash_password
from app.db.base import Base
from app.models.admin_user import AdminUser
from app.models.audit_log import AuditLog
from app.services.admin_user_service import change_admin_password, set_admin_active
from app.services.audit_service import audit_actor, clear_audit_logs, record_event
from app.services.auth_service import issue_token_pair, validate_admin_password
from app.services.dashboard_service import dashboard_data


def _session_factory():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    return engine, sessionmaker(bind=engine, expire_on_commit=False)


def _admin(email: str, name: str) -> AdminUser:
    return AdminUser(
        email=email,
        full_name=name,
        password_hash=hash_password("CurrentPassword!123"),
        is_active=True,
        is_superuser=True,
    )


def test_password_policy_and_session_version_invalidate_all_existing_tokens() -> None:
    engine, sessions = _session_factory()
    try:
        with sessions() as db:
            admin = _admin("admin@example.test", "Administrator")
            db.add(admin)
            db.commit()
            db.refresh(admin)
            actor = audit_actor(admin, "request-password-change")
            access_token, refresh_token = issue_token_pair(admin)

            assert get_current_admin_user(db, access_token, None).id == admin.id
            updated, self_changed = change_admin_password(
                db,
                admin.id,
                current_password="CurrentPassword!123",
                new_password="NewPassword!123",
                actor=actor,
            )
            assert self_changed is True
            assert updated.auth_version == 2

            with pytest.raises(HTTPException) as access_error:
                get_current_admin_user(db, access_token, None)
            assert access_error.value.status_code == 401

            with pytest.raises(HTTPException) as refresh_error:
                refresh(Response(), db, refresh_token)
            assert refresh_error.value.status_code == 401

            legacy_payload = {
                "sub": str(admin.id),
                "type": "access",
                "iat": datetime.now(UTC),
                "exp": datetime.now(UTC) + timedelta(minutes=5),
            }
            legacy_token = jwt.encode(
                legacy_payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
            )
            with pytest.raises(HTTPException) as legacy_error:
                get_current_admin_user(db, legacy_token, None)
            assert legacy_error.value.status_code == 401
    finally:
        engine.dispose()


def test_admin_lockout_protection_and_durable_safe_audit_history() -> None:
    engine, sessions = _session_factory()
    try:
        with sessions() as db:
            first = _admin("first@example.test", "First Administrator")
            second = _admin("second@example.test", "Second Administrator")
            db.add_all([first, second])
            db.commit()
            db.refresh(first)
            db.refresh(second)
            first_actor = audit_actor(first, "request-deactivation")

            with pytest.raises(SurveyError) as self_deactivation:
                set_admin_active(db, first.id, is_active=False, actor=first_actor)
            assert self_deactivation.value.code == "admin_self_deactivation_forbidden"

            set_admin_active(db, second.id, is_active=False, actor=first_actor)
            assert db.get(AdminUser, second.id).auth_version == 2

            # The service check also protects the final account at transaction level.
            inactive_actor = audit_actor(second, "request-final-account")
            with pytest.raises(SurveyError) as final_active:
                set_admin_active(db, first.id, is_active=False, actor=inactive_actor)
            assert final_active.value.code == "admin_last_active_required"

            first_event = record_event(
                db,
                actor=first_actor,
                action="template_created",
                entity_type="survey_template",
                entity_id=42,
                entity_label="Student Experience",
            )
            db.commit()
            db.refresh(first_event)
            retained = clear_audit_logs(db, actor=first_actor)

            events = list(db.scalars(select(AuditLog).order_by(AuditLog.id)).all())
            assert events == [retained]
            assert retained.action == "audit_logs_cleared"
            assert retained.actor_admin_id == first.id
            assert retained.actor_name_snapshot == first.full_name
            assert retained.details_json == {"deleted_count": 2, "scope": "all_existing"}

            with pytest.raises(ValueError, match="Unsafe audit metadata"):
                record_event(
                    db,
                    actor=first_actor,
                    action="template_created",
                    entity_type="survey_template",
                    entity_id=43,
                    entity_label="Another template",
                    details={"password": "must never be stored"},
                )
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "password",
    ["short1!A", "alllowercase123!", "ALLUPPERCASE123!", "NoNumberPassword!", "NoSymbolPassword123"],
)
def test_admin_password_policy_rejects_incomplete_passwords(password: str) -> None:
    with pytest.raises(SurveyError) as error:
        validate_admin_password(password)
    assert error.value.code == "admin_password_invalid"


def test_dashboard_is_local_and_cookie_mutations_require_an_allowed_origin() -> None:
    engine, sessions = _session_factory()
    try:
        with sessions() as db:
            data = dashboard_data(db)
            assert data["analytics_min_group_size"] == 1
            assert settings.export_min_cohort_size == 5
            assert data["selected_campaign"] is None

        denied_request = Request(
            {"type": "http", "method": "POST", "path": "/api/v1/admin/users", "headers": []}
        )
        with pytest.raises(HTTPException) as denied:
            require_admin_mutation_origin(denied_request, "cookie-token", None)
        assert denied.value.status_code == 403

        allowed_request = Request(
            {
                "type": "http",
                "method": "POST",
                "path": "/api/v1/admin/users",
                "headers": [(b"origin", b"http://localhost:3000")],
            }
        )
        assert require_admin_mutation_origin(allowed_request, "cookie-token", None) is None
    finally:
        engine.dispose()
