from sqlalchemy import BigInteger, ForeignKey, Index, Integer, JSON, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


BIGINT = BigInteger().with_variant(Integer, "sqlite")


class SubmittedAnswer(Base):
    __tablename__ = "submitted_answers"
    __table_args__ = (
        UniqueConstraint("submitted_response_id", "question_id", name="uq_submitted_answers_question"),
        Index("ix_submitted_answers_question", "question_id"),
    )

    id: Mapped[int] = mapped_column(BIGINT, primary_key=True, autoincrement=True)
    submitted_response_id: Mapped[int] = mapped_column(
        BIGINT, ForeignKey("submitted_responses.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("survey_questions.id", ondelete="RESTRICT"), nullable=False
    )
    value_json: Mapped[dict[str, object] | None] = mapped_column(JSON)
    comment_text: Mapped[str | None] = mapped_column(Text)
