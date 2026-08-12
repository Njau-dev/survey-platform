from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SurveyTemplate(Base):
    __tablename__ = "survey_templates"
    __table_args__ = (
        CheckConstraint("status IN ('draft','active','retired')", name="ck_templates_status"),
        CheckConstraint("revision >= 1", name="ck_templates_revision"),
        UniqueConstraint("current_locked_version_id", name="uq_templates_current_locked_version"),
        UniqueConstraint("seed_key", name="uq_templates_seed_key"),
        Index("ix_survey_templates_status_name", "status", "name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft", server_default="draft")
    revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    current_locked_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("survey_versions.id", ondelete="RESTRICT", use_alter=True, name="fk_templates_current_version"),
        nullable=True,
    )
    seed_key: Mapped[str | None] = mapped_column(String(120))
    seed_source_hash: Mapped[str | None] = mapped_column(String(64))
    seeded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_admin_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="RESTRICT"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
