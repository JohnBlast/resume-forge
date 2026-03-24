"""llm_usage_events for per-application LLM cost transparency.

Revision ID: 021
Revises: 020
Create Date: 2026-03-24

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "021"
down_revision: Union[str, None] = "020"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    if "llm_usage_events" not in insp.get_table_names():
        op.create_table(
            "llm_usage_events",
            sa.Column("event_id", sa.String(36), primary_key=True),
            sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.application_id", ondelete="CASCADE"), nullable=False),
            sa.Column("trigger", sa.String(64), nullable=False),
            sa.Column("trigger_label", sa.String(256), nullable=False),
            sa.Column("provider", sa.String(32), nullable=False),
            sa.Column("model", sa.String(128), nullable=False),
            sa.Column("input_tokens", sa.Integer(), nullable=True),
            sa.Column("output_tokens", sa.Integer(), nullable=True),
            sa.Column("cost_usd", sa.Float(), nullable=False),
            sa.Column("cost_basis", sa.String(32), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        )
        op.create_index("ix_llm_usage_events_application_id", "llm_usage_events", ["application_id"])


def downgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    if "llm_usage_events" in insp.get_table_names():
        op.drop_index("ix_llm_usage_events_application_id", table_name="llm_usage_events")
        op.drop_table("llm_usage_events")
