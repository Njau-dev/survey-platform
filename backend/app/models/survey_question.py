from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, false, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SurveyQuestion(Base):
    __tablename__ = "survey_questions"
    __table_args__ = (
        UniqueConstraint("content_set_id", "code", name="uq_questions_set_code"),
        UniqueConstraint("section_id", "position", name="uq_questions_section_position"),
        CheckConstraint(
            "question_type IN ('information_block','single_choice','multiple_choice','short_text','long_text',"
            "'rating_scale','agreement_scale','satisfaction_scale','ease_scale','frequency_scale',"
            "'likelihood_scale','matrix')",
            name="ck_questions_type",
        ),
        Index("ix_questions_set_type", "content_set_id", "question_type"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    content_set_id: Mapped[int] = mapped_column(ForeignKey("survey_content_sets.id", ondelete="CASCADE"), nullable=False)
    section_id: Mapped[int] = mapped_column(ForeignKey("survey_sections.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str | None] = mapped_column(String(64))
    question_type: Mapped[str] = mapped_column(String(32), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    comments_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=false())
    comments_prompt: Mapped[str | None] = mapped_column(String(255))
    min_choices: Mapped[int | None] = mapped_column(Integer)
    max_choices: Mapped[int | None] = mapped_column(Integer)
    max_length: Mapped[int | None] = mapped_column(Integer)
    scale_kind: Mapped[str | None] = mapped_column(String(20))
    option_filter_source_question_id: Mapped[int | None] = mapped_column(
        ForeignKey("survey_questions.id", ondelete="RESTRICT")
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
