"""Add recoverable encrypted campaign public tokens.

Revision ID: 20260811_0006
Revises: 20260811_0005
Create Date: 2026-08-11
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260811_0006"
down_revision: Union[str, Sequence[str], None] = "20260811_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Existing hash-only tokens cannot be recovered. NULL deliberately marks those
    # distributions as requiring one administrator-triggered regeneration.
    op.add_column(
        "campaign_institutions",
        sa.Column("public_token_ciphertext", sa.String(length=512), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("campaign_institutions", "public_token_ciphertext")
