"""Add company_profile to applications

Revision ID: 005
Revises: 004
Create Date: 2026-03-20

"""
from alembic import op
import sqlalchemy as sa

revision = "005"
down_revision = "004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "applications",
        sa.Column("company_profile", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("applications", "company_profile")
