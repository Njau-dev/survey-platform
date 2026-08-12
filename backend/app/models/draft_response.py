from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, Integer, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


BIGINT = BigInteger().with_variant(Integer, "sqlite")


class DraftResponse(Base):
    __tablename__ = "draft_responses"
    __table_args__ = (
        CheckConstraint("revision >= 1", name="ck_drafts_revision"),
        UniqueConstraint("participant_record_id", name="uq_drafts_participant"),
        Index("ix_drafts_last_saved", "last_saved_at"),
        Index("ix_drafts_version", "survey_version_id"),
    )

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    participant_record_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("participant_records.id", ondelete="CASCADE"), nullable=False
    )
    survey_version_id: Mapped[int] = mapped_column(
        ForeignKey("survey_versions.id", ondelete="RESTRICT"), nullable=False
    )
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    last_section_id: Mapped[int | None] = mapped_column(
        ForeignKey("survey_sections.id", ondelete="RESTRICT")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_saved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
