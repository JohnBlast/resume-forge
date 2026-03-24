"""Profile global baseline + application comparison snapshot; drop baseline_resumes.

Revision ID: 018
Revises: 017
Create Date: 2026-03-22
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "018"
down_revision: Union[str, None] = "017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    from sqlalchemy import inspect, text

    bind = op.get_bind()
    insp = inspect(bind)

    if "user_profiles" in insp.get_table_names():
        cols = {c["name"] for c in insp.get_columns("user_profiles")}
        if "baseline_original_filename" not in cols:
            op.add_column(
                "user_profiles",
                sa.Column("baseline_original_filename", sa.String(512), nullable=True),
            )
        if "baseline_file_path" not in cols:
            op.add_column(
                "user_profiles",
                sa.Column("baseline_file_path", sa.String(1024), nullable=True),
            )
        if "baseline_extracted_text" not in cols:
            op.add_column(
                "user_profiles",
                sa.Column("baseline_extracted_text", sa.Text(), nullable=True),
            )

    if "applications" in insp.get_table_names():
        cols = {c["name"] for c in insp.get_columns("applications")}
        if "use_baseline_comparison" not in cols:
            op.add_column(
                "applications",
                sa.Column(
                    "use_baseline_comparison",
                    sa.Boolean(),
                    nullable=False,
                    server_default=sa.text("0"),
                ),
            )
        if "baseline_comparison_snapshot" not in cols:
            op.add_column(
                "applications",
                sa.Column("baseline_comparison_snapshot", sa.JSON(), nullable=True),
            )

    if "baseline_resumes" in insp.get_table_names():
        op.execute(text("DROP TABLE IF EXISTS baseline_resumes"))


def downgrade() -> None:
    pass
