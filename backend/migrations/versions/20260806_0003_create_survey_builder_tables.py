"""Create survey builder and immutable version snapshot tables.

Revision ID: 20260806_0003
Revises: 20260805_0002
Create Date: 2026-08-06
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260806_0003"
down_revision: Union[str, Sequence[str], None] = "20260805_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

ROLES = (
    "system_administrator",
    "deputy_principal_academics",
    "hod",
    "trainer",
    "quality_assurance_officer",
    "assessment_officer",
    "trainee",
)
QUESTION_TYPES = (
    "information_block", "single_choice", "multiple_choice", "short_text", "long_text",
    "rating_scale", "agreement_scale", "satisfaction_scale", "ease_scale",
    "frequency_scale", "likelihood_scale", "matrix",
)


def _in_check(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({','.join(repr(value) for value in values)})"


def upgrade() -> None:
    op.create_table(
        "survey_templates",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(16), server_default="draft", nullable=False),
        sa.Column("revision", sa.Integer(), server_default="1", nullable=False),
        sa.Column("current_locked_version_id", sa.Integer(), nullable=True),
        sa.Column("created_by_admin_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('draft','active','retired')", name="ck_templates_status"),
        sa.CheckConstraint("revision >= 1", name="ck_templates_revision"),
        sa.ForeignKeyConstraint(["created_by_admin_id"], ["admin_users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("current_locked_version_id", name="uq_templates_current_locked_version"),
    )
    op.create_index("ix_survey_templates_status_name", "survey_templates", ["status", "name"])

    op.create_table(
        "survey_versions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("template_id", sa.Integer(), nullable=False),
        sa.Column("version_label", sa.String(15), nullable=False),
        sa.Column("version_major", sa.Integer(), nullable=False),
        sa.Column("version_minor", sa.Integer(), nullable=False),
        sa.Column("snapshot_name", sa.String(150), nullable=False),
        sa.Column("snapshot_description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(16), server_default="draft", nullable=False),
        sa.Column("source_template_revision", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("created_by_admin_id", sa.Integer(), nullable=False),
        sa.Column("locked_by_admin_id", sa.Integer(), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("status IN ('draft','locked','superseded')", name="ck_versions_status"),
        sa.CheckConstraint("version_major >= 0 AND version_minor >= 0", name="ck_versions_numbers"),
        sa.ForeignKeyConstraint(["template_id"], ["survey_templates.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_admin_id"], ["admin_users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["locked_by_admin_id"], ["admin_users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("template_id", "version_label", name="uq_versions_template_label"),
        sa.UniqueConstraint("template_id", "version_major", "version_minor", name="uq_versions_template_numbers"),
    )
    op.create_index("ix_versions_template_status", "survey_versions", ["template_id", "status"])
    op.create_foreign_key(
        "fk_templates_current_version", "survey_templates", "survey_versions",
        ["current_locked_version_id"], ["id"], ondelete="RESTRICT",
    )

    op.create_table(
        "survey_content_sets",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("editable_template_id", sa.Integer(), nullable=True),
        sa.Column("survey_version_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "(editable_template_id IS NOT NULL AND survey_version_id IS NULL) OR "
            "(editable_template_id IS NULL AND survey_version_id IS NOT NULL)",
            name="ck_content_sets_exactly_one_owner",
        ),
        sa.ForeignKeyConstraint(["editable_template_id"], ["survey_templates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["survey_version_id"], ["survey_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("editable_template_id", name="uq_content_sets_editable_template"),
        sa.UniqueConstraint("survey_version_id", name="uq_content_sets_version"),
    )

    op.create_table(
        "survey_sections",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("content_set_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["content_set_id"], ["survey_content_sets.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("content_set_id", "position", name="uq_sections_set_position"),
    )
    op.create_index("ix_sections_content_set", "survey_sections", ["content_set_id"])

    op.create_table(
        "survey_questions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("content_set_id", sa.Integer(), nullable=False),
        sa.Column("section_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(64), nullable=True),
        sa.Column("question_type", sa.String(32), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("is_required", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("comments_enabled", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("comments_prompt", sa.String(255), nullable=True),
        sa.Column("min_choices", sa.Integer(), nullable=True),
        sa.Column("max_choices", sa.Integer(), nullable=True),
        sa.Column("max_length", sa.Integer(), nullable=True),
        sa.Column("scale_kind", sa.String(20), nullable=True),
        sa.Column("option_filter_source_question_id", sa.Integer(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(_in_check("question_type", QUESTION_TYPES), name="ck_questions_type"),
        sa.ForeignKeyConstraint(["content_set_id"], ["survey_content_sets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["section_id"], ["survey_sections.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["option_filter_source_question_id"], ["survey_questions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("content_set_id", "code", name="uq_questions_set_code"),
        sa.UniqueConstraint("section_id", "position", name="uq_questions_section_position"),
    )
    op.create_index("ix_questions_set_type", "survey_questions", ["content_set_id", "question_type"])

    op.create_table(
        "question_options",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("content_set_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(255), nullable=False),
        sa.Column("score", sa.SmallInteger(), nullable=True),
        sa.Column("is_exclusion_option", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("source_option_id", sa.Integer(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["content_set_id"], ["survey_content_sets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["survey_questions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_option_id"], ["question_options.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("question_id", "position", name="uq_options_question_position"),
    )
    op.create_index("ix_options_question", "question_options", ["question_id"])

    op.create_table(
        "matrix_rows",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("content_set_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("label", sa.String(500), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["content_set_id"], ["survey_content_sets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_id"], ["survey_questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("question_id", "position", name="uq_matrix_rows_question_position"),
        sa.UniqueConstraint("content_set_id", "code", name="uq_matrix_rows_set_code"),
    )
    op.create_index("ix_matrix_rows_question", "matrix_rows", ["question_id"])

    op.create_table(
        "section_role_visibility",
        sa.Column("section_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(50), nullable=False),
        sa.CheckConstraint(_in_check("role", ROLES), name="ck_section_roles_role"),
        sa.ForeignKeyConstraint(["section_id"], ["survey_sections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("section_id", "role"),
    )
    op.create_index("ix_section_roles_role", "section_role_visibility", ["role"])

    op.create_table(
        "question_role_visibility",
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("role", sa.String(50), nullable=False),
        sa.CheckConstraint(_in_check("role", ROLES), name="ck_question_roles_role"),
        sa.ForeignKeyConstraint(["question_id"], ["survey_questions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("question_id", "role"),
    )
    op.create_index("ix_question_roles_role", "question_role_visibility", ["role"])

    op.create_table(
        "question_rules",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("content_set_id", sa.Integer(), nullable=False),
        sa.Column("source_question_id", sa.Integer(), nullable=False),
        sa.Column("operator", sa.String(24), nullable=False),
        sa.Column("comparison_option_id", sa.Integer(), nullable=True),
        sa.Column("comparison_value", sa.Text(), nullable=True),
        sa.Column("action", sa.String(24), nullable=False),
        sa.Column("target_question_id", sa.Integer(), nullable=True),
        sa.Column("target_section_id", sa.Integer(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "(target_question_id IS NOT NULL AND target_section_id IS NULL) OR "
            "(target_question_id IS NULL AND target_section_id IS NOT NULL)",
            name="ck_rules_exactly_one_target",
        ),
        sa.CheckConstraint(
            "operator IN ('equals','does_not_equal','contains','does_not_contain','is_answered','is_not_answered')",
            name="ck_rules_operator",
        ),
        sa.CheckConstraint(
            "action IN ('show_question','hide_question','show_section','hide_section')",
            name="ck_rules_action",
        ),
        sa.ForeignKeyConstraint(["content_set_id"], ["survey_content_sets.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_question_id"], ["survey_questions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["comparison_option_id"], ["question_options.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["target_question_id"], ["survey_questions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["target_section_id"], ["survey_sections.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("content_set_id", "position", name="uq_rules_set_position"),
    )
    op.create_index("ix_rules_source", "question_rules", ["source_question_id"])
    op.create_index("ix_rules_target_question", "question_rules", ["target_question_id"])
    op.create_index("ix_rules_target_section", "question_rules", ["target_section_id"])


def downgrade() -> None:
    op.drop_table("question_rules")
    op.drop_table("question_role_visibility")
    op.drop_table("section_role_visibility")
    op.drop_table("matrix_rows")
    op.drop_table("question_options")
    op.drop_table("survey_questions")
    op.drop_table("survey_sections")
    op.drop_table("survey_content_sets")
    op.drop_constraint("fk_templates_current_version", "survey_templates", type_="foreignkey")
    op.drop_table("survey_versions")
    op.drop_table("survey_templates")
