"""Add valued_adjacent_capabilities JSON to extracted_jd_requirements.

Revision ID: 014
Revises: 013
Create Date: 2026-03-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "014"
down_revision: Union[str, None] = "013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("extracted_jd_requirements")]
    if "valued_adjacent_capabilities" not in columns:
        with op.batch_alter_table("extracted_jd_requirements") as batch:
            batch.add_column(sa.Column("valued_adjacent_capabilities", sa.Text(), nullable=True))


def downgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("extracted_jd_requirements")]
    if "valued_adjacent_capabilities" in columns:
        with op.batch_alter_table("extracted_jd_requirements") as batch:
            batch.drop_column("valued_adjacent_capabilities")
