"""Add qa_sessions and qa_question_results for Q&A Generator.

Revision ID: 015
Revises: 014
Create Date: 2026-03-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "015"
down_revision: Union[str, None] = "014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    tables = insp.get_table_names()
    if "qa_sessions" not in tables:
        op.create_table(
            "qa_sessions",
            sa.Column("session_id", sa.String(length=36), nullable=False),
            sa.Column("application_id", sa.String(length=36), nullable=False),
            sa.Column("version_id", sa.String(length=36), nullable=False),
            sa.Column("tone_source", sa.String(length=32), nullable=False),
            sa.Column("tone_preset", sa.String(length=32), nullable=True),
            sa.Column("writing_sample", sa.Text(), nullable=True),
            sa.Column("tone_profile", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=True),
            sa.ForeignKeyConstraint(["application_id"], ["applications.application_id"]),
            sa.ForeignKeyConstraint(["version_id"], ["application_versions.version_id"]),
            sa.PrimaryKeyConstraint("session_id"),
        )
        op.create_index(op.f("ix_qa_sessions_version_id"), "qa_sessions", ["version_id"], unique=False)
    if "qa_question_results" not in tables:
        op.create_table(
            "qa_question_results",
            sa.Column("result_id", sa.String(length=36), nullable=False),
            sa.Column("session_id", sa.String(length=36), nullable=False),
            sa.Column("question_text", sa.Text(), nullable=False),
            sa.Column("question_type", sa.String(length=32), nullable=False),
            sa.Column("answer_text", sa.Text(), nullable=False),
            sa.Column("answer_strategy", sa.String(length=32), nullable=False),
            sa.Column("confidence", sa.Float(), nullable=False),
            sa.Column("evidence_bullets", sa.JSON(), nullable=True),
            sa.Column("gap_acknowledged", sa.Boolean(), nullable=False),
            sa.Column("warnings", sa.JSON(), nullable=True),
            sa.Column("was_edited", sa.Boolean(), nullable=False),
            sa.Column("was_copied", sa.Boolean(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("(CURRENT_TIMESTAMP)"), nullable=True),
            sa.ForeignKeyConstraint(["session_id"], ["qa_sessions.session_id"]),
            sa.PrimaryKeyConstraint("result_id"),
        )
        op.create_index(op.f("ix_qa_question_results_session_id"), "qa_question_results", ["session_id"], unique=False)


def downgrade() -> None:
    from sqlalchemy import inspect

    bind = op.get_bind()
    insp = inspect(bind)
    tables = insp.get_table_names()
    if "qa_question_results" in tables:
        op.drop_index(op.f("ix_qa_question_results_session_id"), table_name="qa_question_results")
        op.drop_table("qa_question_results")
    if "qa_sessions" in tables:
        op.drop_index(op.f("ix_qa_sessions_version_id"), table_name="qa_sessions")
        op.drop_table("qa_sessions")
