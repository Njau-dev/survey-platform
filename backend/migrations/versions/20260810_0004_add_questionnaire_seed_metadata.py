"""Add repeatable questionnaire seed metadata.

Revision ID: 20260810_0004
Revises: 20260806_0003
Create Date: 2026-08-10
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260810_0004"
down_revision: Union[str, Sequence[str], None] = "20260806_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("survey_templates", sa.Column("seed_key", sa.String(120), nullable=True))
    op.add_column("survey_templates", sa.Column("seed_source_hash", sa.String(64), nullable=True))
    op.add_column("survey_templates", sa.Column("seeded_at", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint("uq_templates_seed_key", "survey_templates", ["seed_key"])


def downgrade() -> None:
    op.drop_constraint("uq_templates_seed_key", "survey_templates", type_="unique")
    op.drop_column("survey_templates", "seeded_at")
    op.drop_column("survey_templates", "seed_source_hash")
    op.drop_column("survey_templates", "seed_key")
