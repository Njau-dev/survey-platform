from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


BIGINT = BigInteger().with_variant(Integer, "sqlite")


class SubmittedResponse(Base):
    """Anonymous analytical response; intentionally has no ParticipantRecord relationship."""

    __tablename__ = "submitted_responses"
    __table_args__ = (
        Index("ix_submitted_campaign", "campaign_id"),
        Index("ix_submitted_distribution", "campaign_institution_id"),
        Index("ix_submitted_version", "survey_version_id"),
        Index("ix_submitted_role", "selected_role"),
        Index("ix_submitted_campaign_department", "campaign_id", "department_external_id"),
        Index("ix_submitted_at", "submitted_at"),
    )

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("survey_campaigns.id", ondelete="RESTRICT"), nullable=False
    )
    campaign_institution_id: Mapped[int] = mapped_column(
        ForeignKey("campaign_institutions.id", ondelete="RESTRICT"), nullable=False
    )
    survey_version_id: Mapped[int] = mapped_column(
        ForeignKey("survey_versions.id", ondelete="RESTRICT"), nullable=False
    )
    selected_role: Mapped[str] = mapped_column(String(50), nullable=False)
    department_external_id: Mapped[int | None] = mapped_column(BigInteger)
    department_name_snapshot: Mapped[str | None] = mapped_column(String(255))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
