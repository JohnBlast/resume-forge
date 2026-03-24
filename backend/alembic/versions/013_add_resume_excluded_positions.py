"""Add resume_excluded_positions JSON on applications (export-only role filter).

Revision ID: 013
Revises: 012
Create Date: 2026-03-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "013"
down_revision: Union[str, None] = "012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("applications")]
    if "resume_excluded_positions" not in columns:
        with op.batch_alter_table("applications") as batch:
            batch.add_column(sa.Column("resume_excluded_positions", sa.Text(), nullable=True))


def downgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("applications")]
    if "resume_excluded_positions" in columns:
        with op.batch_alter_table("applications") as batch:
            batch.drop_column("resume_excluded_positions")
