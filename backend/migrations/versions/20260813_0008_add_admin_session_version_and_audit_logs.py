"""Add administrator session versioning and durable audit history.

Revision ID: 20260813_0008
Revises: 20260812_0007
Create Date: 2026-08-13
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260813_0008"
down_revision: Union[str, Sequence[str], None] = "20260812_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "admin_users",
        sa.Column("auth_version", sa.Integer(), server_default="1", nullable=False),
    )
    op.add_column(
        "admin_users",
        sa.Column("password_changed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_check_constraint("ck_admin_users_auth_version", "admin_users", "auth_version >= 1")

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("actor_admin_id", sa.Integer(), nullable=False),
        sa.Column("actor_name_snapshot", sa.String(length=150), nullable=False),
        sa.Column("actor_email_snapshot", sa.String(length=255), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=True),
        sa.Column("entity_id", sa.BigInteger(), nullable=True),
        sa.Column("entity_label", sa.String(length=255), nullable=True),
        sa.Column("details_json", sa.JSON(), nullable=True),
        sa.Column("request_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["actor_admin_id"], ["admin_users.id"], name="fk_audit_logs_actor", ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])
    op.create_index("ix_audit_logs_actor_created", "audit_logs", ["actor_admin_id", "created_at"])
    op.create_index("ix_audit_logs_action_created", "audit_logs", ["action", "created_at"])
    op.create_index("ix_audit_logs_entity_created", "audit_logs", ["entity_type", "entity_id", "created_at"])


def downgrade() -> None:
    # MySQL requires the foreign key to be removed before its supporting actor index.
    op.drop_constraint("fk_audit_logs_actor", "audit_logs", type_="foreignkey")
    op.drop_index("ix_audit_logs_entity_created", table_name="audit_logs")
    op.drop_index("ix_audit_logs_action_created", table_name="audit_logs")
    op.drop_index("ix_audit_logs_actor_created", table_name="audit_logs")
    op.drop_index("ix_audit_logs_created_at", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_constraint("ck_admin_users_auth_version", "admin_users", type_="check")
    op.drop_column("admin_users", "password_changed_at")
    op.drop_column("admin_users", "auth_version")
