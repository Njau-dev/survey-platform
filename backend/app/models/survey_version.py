from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SurveyVersion(Base):
    __tablename__ = "survey_versions"
    __table_args__ = (
        CheckConstraint("status IN ('draft','locked','superseded')", name="ck_versions_status"),
        CheckConstraint("version_major >= 0 AND version_minor >= 0", name="ck_versions_numbers"),
        UniqueConstraint("template_id", "version_label", name="uq_versions_template_label"),
        UniqueConstraint("template_id", "version_major", "version_minor", name="uq_versions_template_numbers"),
        Index("ix_versions_template_status", "template_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    template_id: Mapped[int] = mapped_column(ForeignKey("survey_templates.id", ondelete="RESTRICT"), nullable=False)
    version_label: Mapped[str] = mapped_column(String(15), nullable=False)
    version_major: Mapped[int] = mapped_column(Integer, nullable=False)
    version_minor: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_name: Mapped[str] = mapped_column(String(150), nullable=False)
    snapshot_description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft", server_default="draft")
    source_template_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by_admin_id: Mapped[int] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"), nullable=False)
    locked_by_admin_id: Mapped[int | None] = mapped_column(ForeignKey("admin_users.id", ondelete="RESTRICT"))
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
