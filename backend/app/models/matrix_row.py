from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MatrixRow(Base):
    __tablename__ = "matrix_rows"
    __table_args__ = (
        UniqueConstraint("question_id", "position", name="uq_matrix_rows_question_position"),
        UniqueConstraint("content_set_id", "code", name="uq_matrix_rows_set_code"),
        Index("ix_matrix_rows_question", "question_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    content_set_id: Mapped[int] = mapped_column(ForeignKey("survey_content_sets.id", ondelete="CASCADE"), nullable=False)
    question_id: Mapped[int] = mapped_column(ForeignKey("survey_questions.id", ondelete="CASCADE"), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(500), nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
