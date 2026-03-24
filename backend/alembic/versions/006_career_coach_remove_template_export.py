"""Drop resume_templates; remove page_limit and primary_export_format from profiles.

Revision ID: 006
Revises: 005
Create Date: 2026-03-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("resume_templates")
    with op.batch_alter_table("user_profiles") as batch:
        batch.drop_column("page_limit")
        batch.drop_column("primary_export_format")


def downgrade() -> None:
    op.create_table(
        "resume_templates",
        sa.Column("template_id", sa.String(36), primary_key=True),
        sa.Column("profile_id", sa.String(36), sa.ForeignKey("user_profiles.profile_id"), nullable=False),
        sa.Column("file_path", sa.String(512), nullable=False),
        sa.Column("parsed_sections", sa.JSON(), nullable=True),
        sa.Column("ai_writable_sections", sa.JSON(), nullable=True),
        sa.Column("static_sections", sa.JSON(), nullable=True),
        sa.Column("declared_fonts", sa.JSON(), nullable=True),
        sa.Column("uploaded_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    with op.batch_alter_table("user_profiles") as batch:
        batch.add_column(sa.Column("page_limit", sa.Integer(), nullable=True, server_default="2"))
        batch.add_column(sa.Column("primary_export_format", sa.String(16), nullable=True, server_default="docx"))
