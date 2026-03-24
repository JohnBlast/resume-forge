"""Add source_jd_hash to extracted_jd_requirements for JD cache invalidation.

Revision ID: 019
Revises: 018
Create Date: 2026-03-22

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "019"
down_revision: Union[str, None] = "018"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    if "extracted_jd_requirements" in insp.get_table_names():
        cols = {c["name"] for c in insp.get_columns("extracted_jd_requirements")}
        if "source_jd_hash" not in cols:
            op.add_column(
                "extracted_jd_requirements",
                sa.Column("source_jd_hash", sa.String(64), nullable=True),
            )


def downgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    if "extracted_jd_requirements" in insp.get_table_names():
        cols = {c["name"] for c in insp.get_columns("extracted_jd_requirements")}
        if "source_jd_hash" in cols:
            op.drop_column("extracted_jd_requirements", "source_jd_hash")
