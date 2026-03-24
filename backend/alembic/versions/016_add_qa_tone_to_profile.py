"""Add Q&A tone fields to user_profiles.

Revision ID: 016
Revises: 015
Create Date: 2026-03-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "016"
down_revision: Union[str, None] = "015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    cols = {c["name"] for c in insp.get_columns("user_profiles")}
    if "qa_tone_source" not in cols:
        with op.batch_alter_table("user_profiles") as batch:
            batch.add_column(
                sa.Column("qa_tone_source", sa.String(length=32), nullable=False, server_default="preset")
            )
            batch.add_column(sa.Column("qa_tone_preset", sa.String(length=32), nullable=True))
            batch.add_column(sa.Column("qa_writing_sample", sa.Text(), nullable=True))
            batch.add_column(sa.Column("qa_tone_profile", sa.JSON(), nullable=True))


def downgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    cols = {c["name"] for c in insp.get_columns("user_profiles")}
    if "qa_tone_source" in cols:
        with op.batch_alter_table("user_profiles") as batch:
            batch.drop_column("qa_tone_profile")
            batch.drop_column("qa_writing_sample")
            batch.drop_column("qa_tone_preset")
            batch.drop_column("qa_tone_source")
