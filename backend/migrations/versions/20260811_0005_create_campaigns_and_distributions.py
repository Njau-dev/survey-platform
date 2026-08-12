"""Create survey campaigns and institution distributions.

Revision ID: 20260811_0005
Revises: 20260810_0004
Create Date: 2026-08-11
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260811_0005"
down_revision: Union[str, Sequence[str], None] = "20260810_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "survey_campaigns",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("slug", sa.String(160), nullable=False),
        sa.Column("survey_version_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), server_default="draft", nullable=False),
        sa.Column("revision", sa.Integer(), server_default="1", nullable=False),
        sa.Column("opens_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closes_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_admin_id", sa.Integer(), nullable=False),
        sa.Column("published_by_admin_id", sa.Integer(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint(
            "status IN ('draft','scheduled','published','paused','closed','archived')",
            name="ck_campaigns_status",
        ),
        sa.CheckConstraint("revision >= 1", name="ck_campaigns_revision"),
        sa.CheckConstraint(
            "closes_at IS NULL OR opens_at IS NULL OR closes_at > opens_at",
            name="ck_campaigns_date_range",
        ),
        sa.ForeignKeyConstraint(["survey_version_id"], ["survey_versions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["created_by_admin_id"], ["admin_users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["published_by_admin_id"], ["admin_users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_campaigns_slug"),
    )
    op.create_index("ix_campaigns_status_opens", "survey_campaigns", ["status", "opens_at"])
    op.create_index("ix_campaigns_status_closes", "survey_campaigns", ["status", "closes_at"])
    op.create_index("ix_campaigns_version", "survey_campaigns", ["survey_version_id"])

    op.create_table(
        "campaign_institutions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("institution_id", sa.Integer(), nullable=False),
        sa.Column("institution_name_snapshot", sa.String(255), nullable=False),
        sa.Column("institution_domain_snapshot", sa.String(253), nullable=False),
        sa.Column("institution_slug", sa.String(100), nullable=False),
        sa.Column("public_token_hash", sa.String(64), nullable=False),
        sa.Column("token_prefix", sa.String(10), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("assigned_by_admin_id", sa.Integer(), nullable=False),
        sa.Column("token_issued_by_admin_id", sa.Integer(), nullable=False),
        sa.Column("token_issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("length(public_token_hash) = 64", name="ck_campaign_institutions_token_hash_length"),
        sa.ForeignKeyConstraint(["campaign_id"], ["survey_campaigns.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["institution_id"], ["institutions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["assigned_by_admin_id"], ["admin_users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["token_issued_by_admin_id"], ["admin_users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("campaign_id", "institution_id", name="uq_campaign_institutions_campaign_institution"),
        sa.UniqueConstraint("campaign_id", "institution_slug", name="uq_campaign_institutions_campaign_slug"),
        sa.UniqueConstraint("public_token_hash", name="uq_campaign_institutions_token_hash"),
    )
    op.create_index(
        "ix_campaign_institutions_campaign_enabled",
        "campaign_institutions",
        ["campaign_id", "enabled"],
    )
    op.create_index(
        "ix_campaign_institutions_institution",
        "campaign_institutions",
        ["institution_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_campaign_institutions_institution", table_name="campaign_institutions")
    op.drop_index("ix_campaign_institutions_campaign_enabled", table_name="campaign_institutions")
    op.drop_table("campaign_institutions")
    op.drop_index("ix_campaigns_version", table_name="survey_campaigns")
    op.drop_index("ix_campaigns_status_closes", table_name="survey_campaigns")
    op.drop_index("ix_campaigns_status_opens", table_name="survey_campaigns")
    op.drop_table("survey_campaigns")
