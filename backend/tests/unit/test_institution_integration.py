from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.exceptions import SuspiciousInstitutionSnapshotError
from app.db.base import Base
from app.integrations.tvet_prime_client import TvetPrimeDepartment, TvetPrimeInstitution
from app.models.department import Department
from app.models.institution import Institution
from app.services.institution_sync_service import get_departments, sync_institutions


class FakeTvetPrimeClient:
    def __init__(self, institutions=None, departments=None) -> None:
        self.institution_records = institutions or []
        self.department_records = departments or []
        self.department_calls = 0

    def institutions(self, *, request_id: str):
        return self.institution_records

    def departments(self, *, domain: str, request_id: str):
        self.department_calls += 1
        return self.department_records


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


def test_institution_sync_normalizes_domains_and_marks_missing_inactive(db: Session) -> None:
    client = FakeTvetPrimeClient(
        institutions=[
            TvetPrimeInstitution(name="First Institute", domain="FIRST.TVETPRIME.CO.KE."),
            TvetPrimeInstitution(name="Second Institute", domain="second.tvetprime.co.ke"),
        ]
    )

    first_result = sync_institutions(db, client, request_id="request-1")
    assert first_result.created == 2

    client.institution_records = [
        TvetPrimeInstitution(name="Second Institute Renamed", domain="second.tvetprime.co.ke")
    ]
    second_result = sync_institutions(db, client, request_id="request-2")

    institutions = {
        item.domain: item for item in db.scalars(select(Institution)).all()
    }
    assert institutions["first.tvetprime.co.ke"].is_active is False
    assert institutions["second.tvetprime.co.ke"].is_active is True
    assert institutions["second.tvetprime.co.ke"].name == "Second Institute Renamed"
    assert second_result.updated == 1
    assert second_result.deactivated == 1


def test_empty_institution_snapshot_does_not_change_local_records(db: Session) -> None:
    now = datetime.now(UTC)
    existing = Institution(
        name="Existing Institute",
        domain="existing.tvetprime.co.ke",
        is_active=True,
        last_seen_at=now,
        last_synced_at=now,
    )
    db.add(existing)
    db.commit()

    with pytest.raises(SuspiciousInstitutionSnapshotError):
        sync_institutions(db, FakeTvetPrimeClient(), request_id="request-empty")

    db.refresh(existing)
    assert existing.is_active is True


def test_departments_are_cached_for_24_hours_and_scoped_by_institution(db: Session) -> None:
    now = datetime.now(UTC)
    first = Institution(
        name="First Institute",
        domain="first.tvetprime.co.ke",
        is_active=True,
        last_seen_at=now,
        last_synced_at=now,
    )
    second = Institution(
        name="Second Institute",
        domain="second.tvetprime.co.ke",
        is_active=True,
        last_seen_at=now,
        last_synced_at=now,
    )
    db.add_all([first, second])
    db.commit()

    client = FakeTvetPrimeClient(
        departments=[TvetPrimeDepartment(id=12, name="Electrical Engineering")]
    )
    first_result = get_departments(
        db,
        client,
        institution_id=first.id,
        request_id="request-departments-1",
    )
    cached_result = get_departments(
        db,
        client,
        institution_id=first.id,
        request_id="request-departments-2",
    )
    second_result = get_departments(
        db,
        client,
        institution_id=second.id,
        request_id="request-departments-3",
    )

    assert first_result.refreshed is True
    assert cached_result.refreshed is False
    assert second_result.refreshed is True
    assert client.department_calls == 2
    assert db.scalar(select(Department).where(Department.institution_id == first.id)).external_id == 12
    assert db.scalar(select(Department).where(Department.institution_id == second.id)).external_id == 12


def test_department_refresh_marks_missing_departments_inactive(db: Session) -> None:
    now = datetime.now(UTC)
    institution = Institution(
        name="Institute",
        domain="institute.tvetprime.co.ke",
        is_active=True,
        last_seen_at=now,
        last_synced_at=now,
    )
    db.add(institution)
    db.commit()

    client = FakeTvetPrimeClient(
        departments=[TvetPrimeDepartment(id=12, name="Electrical Engineering")]
    )
    get_departments(
        db,
        client,
        institution_id=institution.id,
        request_id="request-departments-1",
    )
    client.department_records = []
    result = get_departments(
        db,
        client,
        institution_id=institution.id,
        request_id="request-departments-2",
        force_refresh=True,
    )

    department = db.scalar(select(Department))
    assert department is not None and department.is_active is False
    assert result.departments == []
