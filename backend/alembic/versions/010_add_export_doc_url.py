"""Add export_doc_url to application_versions for Google Docs export.

Revision ID: 010
Revises: 009
Create Date: 2026-03-21

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision: str = "010"
down_revision: Union[str, None] = "009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("application_versions")]
    if "export_doc_url" not in columns:
        op.add_column(
            "application_versions",
            sa.Column("export_doc_url", sa.String(1024), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    insp = inspect(bind)
    columns = [c["name"] for c in insp.get_columns("application_versions")]
    if "export_doc_url" in columns:
        op.drop_column("application_versions", "export_doc_url")
