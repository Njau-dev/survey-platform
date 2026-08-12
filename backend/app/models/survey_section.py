from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SurveySection(Base):
    __tablename__ = "survey_sections"
    __table_args__ = (
        UniqueConstraint("content_set_id", "position", name="uq_sections_set_position"),
        Index("ix_sections_content_set", "content_set_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    content_set_id: Mapped[int] = mapped_column(ForeignKey("survey_content_sets.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
