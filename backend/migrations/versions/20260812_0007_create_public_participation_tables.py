"""Create Day 5 participation, draft, and anonymous response tables.

Revision ID: 20260812_0007
Revises: 20260811_0006
Create Date: 2026-08-12
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260812_0007"
down_revision: Union[str, Sequence[str], None] = "20260811_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "participant_records",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("campaign_institution_id", sa.Integer(), nullable=False),
        sa.Column("identifier_type", sa.String(24), nullable=False),
        sa.Column("identifier_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("selected_role", sa.String(50), nullable=True),
        sa.Column("allowed_roles", sa.JSON(), nullable=True),
        sa.Column("role_selection_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("department_external_id", sa.BigInteger(), nullable=True),
        sa.Column("department_name_snapshot", sa.String(255), nullable=True),
        sa.Column("session_token_hash", sa.String(64), nullable=True),
        sa.Column("session_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submission_idempotency_hash", sa.String(64), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_on", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("identifier_type IN ('email','admission_number')", name="ck_participants_identifier_type"),
        sa.CheckConstraint(
            "status IN ('pending_role_selection','not_started','in_progress','submitted')",
            name="ck_participants_status",
        ),
        sa.ForeignKeyConstraint(
            ["campaign_institution_id"], ["campaign_institutions.id"],
            name="fk_participants_distribution", ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "campaign_institution_id", "identifier_hash", name="uq_participants_distribution_identifier"
        ),
        sa.UniqueConstraint("session_token_hash", name="uq_participants_session_hash"),
        sa.UniqueConstraint("submission_idempotency_hash", name="uq_participants_idempotency_hash"),
    )
    op.create_index("ix_participants_distribution_status", "participant_records", ["campaign_institution_id", "status"])
    op.create_index("ix_participants_session_expiry", "participant_records", ["session_expires_at"])
    op.create_index("ix_participants_last_activity", "participant_records", ["last_activity_at"])
    op.create_index("ix_participants_completed_on", "participant_records", ["completed_on"])

    op.create_table(
        "draft_responses",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("participant_record_id", sa.BigInteger(), nullable=False),
        sa.Column("survey_version_id", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), server_default="1", nullable=False),
        sa.Column("last_section_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("last_saved_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.CheckConstraint("revision >= 1", name="ck_drafts_revision"),
        sa.ForeignKeyConstraint(["last_section_id"], ["survey_sections.id"], name="fk_drafts_last_section", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["participant_record_id"], ["participant_records.id"], name="fk_drafts_participant", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["survey_version_id"], ["survey_versions.id"], name="fk_drafts_version", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("participant_record_id", name="uq_drafts_participant"),
    )
    op.create_index("ix_drafts_last_saved", "draft_responses", ["last_saved_at"])
    op.create_index("ix_drafts_version", "draft_responses", ["survey_version_id"])

    op.create_table(
        "draft_answers",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("draft_response_id", sa.BigInteger(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("value_json", sa.JSON(), nullable=True),
        sa.Column("comment_text", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["draft_response_id"], ["draft_responses.id"], name="fk_draft_answers_draft", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["survey_questions.id"], name="fk_draft_answers_question", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("draft_response_id", "question_id", name="uq_draft_answers_question"),
    )
    op.create_index("ix_draft_answers_question", "draft_answers", ["question_id"])

    op.create_table(
        "submitted_responses",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("campaign_institution_id", sa.Integer(), nullable=False),
        sa.Column("survey_version_id", sa.Integer(), nullable=False),
        sa.Column("selected_role", sa.String(50), nullable=False),
        sa.Column("department_external_id", sa.BigInteger(), nullable=True),
        sa.Column("department_name_snapshot", sa.String(255), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["survey_campaigns.id"], name="fk_submitted_campaign", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["campaign_institution_id"], ["campaign_institutions.id"], name="fk_submitted_distribution", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["survey_version_id"], ["survey_versions.id"], name="fk_submitted_version", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_submitted_campaign", "submitted_responses", ["campaign_id"])
    op.create_index("ix_submitted_distribution", "submitted_responses", ["campaign_institution_id"])
    op.create_index("ix_submitted_version", "submitted_responses", ["survey_version_id"])
    op.create_index("ix_submitted_role", "submitted_responses", ["selected_role"])
    op.create_index("ix_submitted_campaign_department", "submitted_responses", ["campaign_id", "department_external_id"])
    op.create_index("ix_submitted_at", "submitted_responses", ["submitted_at"])

    op.create_table(
        "submitted_answers",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("submitted_response_id", sa.BigInteger(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("value_json", sa.JSON(), nullable=True),
        sa.Column("comment_text", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["question_id"], ["survey_questions.id"], name="fk_submitted_answers_question", ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["submitted_response_id"], ["submitted_responses.id"], name="fk_submitted_answers_response", ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("submitted_response_id", "question_id", name="uq_submitted_answers_question"),
    )
    op.create_index("ix_submitted_answers_question", "submitted_answers", ["question_id"])


def downgrade() -> None:
    op.drop_index("ix_submitted_answers_question", table_name="submitted_answers")
    op.drop_table("submitted_answers")
    op.drop_index("ix_submitted_at", table_name="submitted_responses")
    op.drop_index("ix_submitted_campaign_department", table_name="submitted_responses")
    op.drop_index("ix_submitted_role", table_name="submitted_responses")
    op.drop_index("ix_submitted_version", table_name="submitted_responses")
    op.drop_index("ix_submitted_distribution", table_name="submitted_responses")
    op.drop_index("ix_submitted_campaign", table_name="submitted_responses")
    op.drop_table("submitted_responses")
    op.drop_index("ix_draft_answers_question", table_name="draft_answers")
    op.drop_table("draft_answers")
    op.drop_index("ix_drafts_version", table_name="draft_responses")
    op.drop_index("ix_drafts_last_saved", table_name="draft_responses")
    op.drop_table("draft_responses")
    op.drop_index("ix_participants_completed_on", table_name="participant_records")
    op.drop_index("ix_participants_last_activity", table_name="participant_records")
    op.drop_index("ix_participants_session_expiry", table_name="participant_records")
    op.drop_index("ix_participants_distribution_status", table_name="participant_records")
    op.drop_table("participant_records")
