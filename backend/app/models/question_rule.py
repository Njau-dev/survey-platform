from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class QuestionRule(Base):
    __tablename__ = "question_rules"
    __table_args__ = (
        CheckConstraint(
            "(target_question_id IS NOT NULL AND target_section_id IS NULL) OR "
            "(target_question_id IS NULL AND target_section_id IS NOT NULL)",
            name="ck_rules_exactly_one_target",
        ),
        CheckConstraint(
            "operator IN ('equals','does_not_equal','contains','does_not_contain','is_answered','is_not_answered')",
            name="ck_rules_operator",
        ),
        CheckConstraint(
            "action IN ('show_question','hide_question','show_section','hide_section')",
            name="ck_rules_action",
        ),
        UniqueConstraint("content_set_id", "position", name="uq_rules_set_position"),
        Index("ix_rules_source", "source_question_id"),
        Index("ix_rules_target_question", "target_question_id"),
        Index("ix_rules_target_section", "target_section_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    content_set_id: Mapped[int] = mapped_column(ForeignKey("survey_content_sets.id", ondelete="CASCADE"), nullable=False)
    source_question_id: Mapped[int] = mapped_column(ForeignKey("survey_questions.id", ondelete="RESTRICT"), nullable=False)
    operator: Mapped[str] = mapped_column(String(24), nullable=False)
    comparison_option_id: Mapped[int | None] = mapped_column(ForeignKey("question_options.id", ondelete="RESTRICT"))
    comparison_value: Mapped[str | None] = mapped_column(Text)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    target_question_id: Mapped[int | None] = mapped_column(ForeignKey("survey_questions.id", ondelete="RESTRICT"))
    target_section_id: Mapped[int | None] = mapped_column(ForeignKey("survey_sections.id", ondelete="RESTRICT"))
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
