"""Add city, country, product to bullet_bank_entries and selected_bullets.

Revision ID: 011
Revises: 010
Create Date: 2026-03-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "011"
down_revision: Union[str, None] = "010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    # bullet_bank_entries
    bb_columns = [c["name"] for c in insp.get_columns("bullet_bank_entries")]
    if "city" not in bb_columns:
        op.add_column("bullet_bank_entries", sa.Column("city", sa.String(128), nullable=True))
    if "country" not in bb_columns:
        op.add_column("bullet_bank_entries", sa.Column("country", sa.String(128), nullable=True))
    if "product" not in bb_columns:
        op.add_column("bullet_bank_entries", sa.Column("product", sa.String(255), nullable=True))

    # selected_bullets
    sb_columns = [c["name"] for c in insp.get_columns("selected_bullets")]
    if "role_city" not in sb_columns:
        op.add_column("selected_bullets", sa.Column("role_city", sa.String(128), nullable=True))
    if "role_country" not in sb_columns:
        op.add_column("selected_bullets", sa.Column("role_country", sa.String(128), nullable=True))
    if "role_product" not in sb_columns:
        op.add_column("selected_bullets", sa.Column("role_product", sa.String(255), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)

    sb_columns = [c["name"] for c in insp.get_columns("selected_bullets")]
    for col in ("role_city", "role_country", "role_product"):
        if col in sb_columns:
            op.drop_column("selected_bullets", col)

    bb_columns = [c["name"] for c in insp.get_columns("bullet_bank_entries")]
    for col in ("city", "country", "product"):
        if col in bb_columns:
            op.drop_column("bullet_bank_entries", col)
