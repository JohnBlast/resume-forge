"""Add include_early_careers to applications (resume / UI toggle).

Revision ID: 012
Revises: 011
Create Date: 2026-03-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "012"
down_revision: Union[str, None] = "011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("applications")]
    if "include_early_careers" not in columns:
        with op.batch_alter_table("applications") as batch:
            batch.add_column(
                sa.Column("include_early_careers", sa.Boolean(), nullable=False, server_default=sa.text("1"))
            )


def downgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("applications")]
    if "include_early_careers" in columns:
        with op.batch_alter_table("applications") as batch:
            batch.drop_column("include_early_careers")
