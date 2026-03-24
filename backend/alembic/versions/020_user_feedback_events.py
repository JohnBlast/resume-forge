"""user_feedback_events table for learning signals (no LLM retraining).

Revision ID: 020
Revises: 019
Create Date: 2026-03-24

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "020"
down_revision: Union[str, None] = "019"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    if "user_feedback_events" not in insp.get_table_names():
        op.create_table(
            "user_feedback_events",
            sa.Column("event_id", sa.String(36), primary_key=True),
            sa.Column("event_type", sa.String(64), nullable=False),
            sa.Column("payload", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )


def downgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    if "user_feedback_events" in insp.get_table_names():
        op.drop_table("user_feedback_events")
