"""Add model_config_overrides to user_profiles

Revision ID: 004
Revises: 003
Create Date: 2026-03-20

"""
from alembic import op
import sqlalchemy as sa

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_profiles",
        sa.Column("model_config_overrides", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("user_profiles", "model_config_overrides")
