from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class CampaignInstitution(Base):
    __tablename__ = "campaign_institutions"
    __table_args__ = (
        UniqueConstraint("campaign_id", "institution_id", name="uq_campaign_institutions_campaign_institution"),
        UniqueConstraint("campaign_id", "institution_slug", name="uq_campaign_institutions_campaign_slug"),
        UniqueConstraint("public_token_hash", name="uq_campaign_institutions_token_hash"),
        CheckConstraint("length(public_token_hash) = 64", name="ck_campaign_institutions_token_hash_length"),
        Index("ix_campaign_institutions_campaign_enabled", "campaign_id", "enabled"),
        Index("ix_campaign_institutions_institution", "institution_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("survey_campaigns.id", ondelete="RESTRICT"), nullable=False
    )
    institution_id: Mapped[int] = mapped_column(
        ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False
    )
    institution_name_snapshot: Mapped[str] = mapped_column(String(255), nullable=False)
    institution_domain_snapshot: Mapped[str] = mapped_column(String(253), nullable=False)
    institution_slug: Mapped[str] = mapped_column(String(100), nullable=False)
    public_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    public_token_ciphertext: Mapped[str | None] = mapped_column(String(512))
    token_prefix: Mapped[str] = mapped_column(String(10), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    assigned_by_admin_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="RESTRICT"), nullable=False
    )
    token_issued_by_admin_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="RESTRICT"), nullable=False
    )
    token_issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
