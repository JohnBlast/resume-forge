"""Add sort_order to applications for Kanban column ordering.

Revision ID: 008
Revises: 007
Create Date: 2026-03-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "008"
down_revision: Union[str, None] = "007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("applications")]
    if "sort_order" not in columns:
        with op.batch_alter_table("applications") as batch:
            batch.add_column(sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"))


def downgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("applications")]
    if "sort_order" in columns:
        with op.batch_alter_table("applications") as batch:
            batch.drop_column("sort_order")
