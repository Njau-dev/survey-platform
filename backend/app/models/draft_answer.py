from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Index, Integer, JSON, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


BIGINT = BigInteger().with_variant(Integer, "sqlite")


class DraftAnswer(Base):
    __tablename__ = "draft_answers"
    __table_args__ = (
        UniqueConstraint("draft_response_id", "question_id", name="uq_draft_answers_question"),
        Index("ix_draft_answers_question", "question_id"),
    )

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    draft_response_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("draft_responses.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("survey_questions.id", ondelete="RESTRICT"), nullable=False
    )
    value_json: Mapped[dict[str, object] | None] = mapped_column(JSON)
    comment_text: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
