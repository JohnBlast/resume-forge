"""Add status_updated_at to applications for accurate 'when applied' display.

Revision ID: 009
Revises: 008
Create Date: 2026-03-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

revision: str = "009"
down_revision: Union[str, None] = "008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("applications")]
    if "status_updated_at" not in columns:
        with op.batch_alter_table("applications") as batch:
            batch.add_column(
                sa.Column(
                    "status_updated_at",
                    sa.DateTime(timezone=True),
                    nullable=True,
                )
            )
        # Backfill: set status_updated_at = updated_at for existing rows
        op.execute(text("UPDATE applications SET status_updated_at = updated_at WHERE status_updated_at IS NULL"))


def downgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("applications")]
    if "status_updated_at" in columns:
        with op.batch_alter_table("applications") as batch:
            batch.drop_column("status_updated_at")
