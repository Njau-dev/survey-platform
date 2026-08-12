from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SurveyContentSet(Base):
    __tablename__ = "survey_content_sets"
    __table_args__ = (
        CheckConstraint(
            "(editable_template_id IS NOT NULL AND survey_version_id IS NULL) OR "
            "(editable_template_id IS NULL AND survey_version_id IS NOT NULL)",
            name="ck_content_sets_exactly_one_owner",
        ),
        UniqueConstraint("editable_template_id", name="uq_content_sets_editable_template"),
        UniqueConstraint("survey_version_id", name="uq_content_sets_version"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    editable_template_id: Mapped[int | None] = mapped_column(
        ForeignKey("survey_templates.id", ondelete="CASCADE"), nullable=True
    )
    survey_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("survey_versions.id", ondelete="CASCADE"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

