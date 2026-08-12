from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class QuestionRoleVisibility(Base):
    __tablename__ = "question_role_visibility"
    __table_args__ = (
        CheckConstraint(
            "role IN ('system_administrator','deputy_principal_academics','hod','trainer',"
            "'quality_assurance_officer','assessment_officer','trainee')",
            name="ck_question_roles_role",
        ),
        Index("ix_question_roles_role", "role"),
    )

    question_id: Mapped[int] = mapped_column(
        ForeignKey("survey_questions.id", ondelete="CASCADE"), primary_key=True
    )
    role: Mapped[str] = mapped_column(String(50), primary_key=True)
