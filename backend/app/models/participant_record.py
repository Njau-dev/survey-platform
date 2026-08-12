from datetime import date, datetime

from sqlalchemy import BigInteger, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, JSON, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


BIGINT = BigInteger().with_variant(Integer, "sqlite")


class ParticipantRecord(Base):
    """Identity-aware participation state. Never reference this from anonymous tables."""

    __tablename__ = "participant_records"
    __table_args__ = (
        CheckConstraint("identifier_type IN ('email','admission_number')", name="ck_participants_identifier_type"),
        CheckConstraint(
            "status IN ('pending_role_selection','not_started','in_progress','submitted')",
            name="ck_participants_status",
        ),
        UniqueConstraint(
            "campaign_institution_id", "identifier_hash", name="uq_participants_distribution_identifier"
        ),
        UniqueConstraint("session_token_hash", name="uq_participants_session_hash"),
        UniqueConstraint("submission_idempotency_hash", name="uq_participants_idempotency_hash"),
        Index("ix_participants_distribution_status", "campaign_institution_id", "status"),
        Index("ix_participants_session_expiry", "session_expires_at"),
        Index("ix_participants_last_activity", "last_activity_at"),
        Index("ix_participants_completed_on", "completed_on"),
    )

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    campaign_institution_id: Mapped[int] = mapped_column(
        ForeignKey("campaign_institutions.id", ondelete="RESTRICT"), nullable=False
    )
    identifier_type: Mapped[str] = mapped_column(String(24), nullable=False)
    identifier_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    selected_role: Mapped[str | None] = mapped_column(String(50))
    allowed_roles: Mapped[list[str] | None] = mapped_column(JSON)
    role_selection_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    department_external_id: Mapped[int | None] = mapped_column(BigInteger)
    department_name_snapshot: Mapped[str | None] = mapped_column(String(255))
    session_token_hash: Mapped[str | None] = mapped_column(String(64))
    session_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submission_idempotency_hash: Mapped[str | None] = mapped_column(String(64))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_activity_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_on: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
