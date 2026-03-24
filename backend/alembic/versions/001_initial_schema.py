"""Initial schema - all models

Revision ID: 001
Revises:
Create Date: 2026-03-20

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "user_profiles",
        sa.Column("profile_id", sa.String(36), primary_key=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("location", sa.String(255), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(64), nullable=True),
        sa.Column("linkedin_url", sa.String(512), nullable=True),
        sa.Column("target_titles", sa.JSON(), nullable=True),
        sa.Column("target_industries", sa.JSON(), nullable=True),
        sa.Column("seniority_level", sa.String(64), nullable=True),
        sa.Column("employment_type", sa.String(64), nullable=True),
        sa.Column("emphasis_skills", sa.JSON(), nullable=True),
        sa.Column("exclusions", sa.JSON(), nullable=True),
        sa.Column("preferred_tone", sa.String(64), nullable=True),
        sa.Column("max_bullets_per_role", sa.Integer(), nullable=True),
        sa.Column("page_limit", sa.Integer(), nullable=True),
        sa.Column("primary_export_format", sa.String(16), nullable=True),
        sa.Column("static_prompt", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "bullet_bank_entries",
        sa.Column("bullet_id", sa.String(36), primary_key=True),
        sa.Column("profile_id", sa.String(36), sa.ForeignKey("user_profiles.profile_id"), nullable=False),
        sa.Column("company", sa.String(255), nullable=False),
        sa.Column("job_title", sa.String(255), nullable=False),
        sa.Column("date_range_start", sa.String(64), nullable=True),
        sa.Column("date_range_end", sa.String(64), nullable=True),
        sa.Column("bullet_text", sa.Text(), nullable=False),
        sa.Column("early_career", sa.Boolean(), nullable=True),
        sa.Column("import_source", sa.String(32), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "skills_bank_entries",
        sa.Column("skill_id", sa.String(36), primary_key=True),
        sa.Column("profile_id", sa.String(36), sa.ForeignKey("user_profiles.profile_id"), nullable=False),
        sa.Column("skill_name", sa.String(255), nullable=False),
        sa.Column("category", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "few_shot_examples",
        sa.Column("example_id", sa.String(36), primary_key=True),
        sa.Column("profile_id", sa.String(36), sa.ForeignKey("user_profiles.profile_id"), nullable=False),
        sa.Column("weak_bullet", sa.Text(), nullable=False),
        sa.Column("strong_bullet", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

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

    op.create_table(
        "applications",
        sa.Column("application_id", sa.String(36), primary_key=True),
        sa.Column("profile_id", sa.String(36), sa.ForeignKey("user_profiles.profile_id"), nullable=False),
        sa.Column("company_name", sa.String(255), nullable=False),
        sa.Column("role_title", sa.String(255), nullable=False),
        sa.Column("status", sa.String(32), nullable=True),
        sa.Column("jd_text", sa.Text(), nullable=True),
        sa.Column("dynamic_prompt", sa.Text(), nullable=True),
        sa.Column("latest_hr_score", sa.Float(), nullable=True),
        sa.Column("latest_ats_score", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "extracted_jd_requirements",
        sa.Column("extraction_id", sa.String(36), primary_key=True),
        sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.application_id"), nullable=False),
        sa.Column("explicit_requirements", sa.JSON(), nullable=True),
        sa.Column("implicit_requirements", sa.JSON(), nullable=True),
        sa.Column("key_skills", sa.JSON(), nullable=True),
        sa.Column("seniority_signals", sa.JSON(), nullable=True),
        sa.Column("extracted_keywords", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "application_versions",
        sa.Column("version_id", sa.String(36), primary_key=True),
        sa.Column("application_id", sa.String(36), sa.ForeignKey("applications.application_id"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("trigger", sa.String(32), nullable=False),
        sa.Column("summary_text", sa.Text(), nullable=True),
        sa.Column("role_display_modes", sa.JSON(), nullable=True),
        sa.Column("condensed_lines", sa.JSON(), nullable=True),
        sa.Column("checker_results", sa.JSON(), nullable=True),
        sa.Column("nli_scores", sa.JSON(), nullable=True),
        sa.Column("ats_score", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "selected_bullets",
        sa.Column("selected_bullet_id", sa.String(36), primary_key=True),
        sa.Column("version_id", sa.String(36), sa.ForeignKey("application_versions.version_id"), nullable=False),
        sa.Column("source_bullet_id", sa.String(36), sa.ForeignKey("bullet_bank_entries.bullet_id"), nullable=False),
        sa.Column("role_company", sa.String(255), nullable=False),
        sa.Column("role_title", sa.String(255), nullable=False),
        sa.Column("date_range", sa.String(128), nullable=True),
        sa.Column("original_text", sa.Text(), nullable=False),
        sa.Column("rewritten_text", sa.Text(), nullable=False),
        sa.Column("display_mode", sa.String(32), nullable=True),
        sa.Column("relevance_score", sa.Integer(), nullable=True),
        sa.Column("checker_status", sa.String(32), nullable=True),
        sa.Column("checker_flag_reason", sa.Text(), nullable=True),
        sa.Column("nli_entailment_score", sa.Float(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "relevance_rankings",
        sa.Column("ranking_id", sa.String(36), primary_key=True),
        sa.Column("version_id", sa.String(36), sa.ForeignKey("application_versions.version_id"), nullable=False),
        sa.Column("bullet_id", sa.String(36), sa.ForeignKey("bullet_bank_entries.bullet_id"), nullable=False),
        sa.Column("relevance_score", sa.Integer(), nullable=False),
        sa.Column("selected_by_ai", sa.Boolean(), nullable=True),
    )

    op.create_table(
        "hr_reports",
        sa.Column("report_id", sa.String(36), primary_key=True),
        sa.Column("version_id", sa.String(36), sa.ForeignKey("application_versions.version_id"), nullable=False),
        sa.Column("overall_score", sa.Float(), nullable=False),
        sa.Column("category_scores", sa.JSON(), nullable=True),
        sa.Column("gaps", sa.JSON(), nullable=True),
        sa.Column("recommendations", sa.JSON(), nullable=True),
        sa.Column("overall_recommendation", sa.String(64), nullable=False),
        sa.Column("recommendation_rationale", sa.String(1024), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("hr_reports")
    op.drop_table("relevance_rankings")
    op.drop_table("selected_bullets")
    op.drop_table("application_versions")
    op.drop_table("extracted_jd_requirements")
    op.drop_table("applications")
    op.drop_table("resume_templates")
    op.drop_table("few_shot_examples")
    op.drop_table("skills_bank_entries")
    op.drop_table("bullet_bank_entries")
    op.drop_table("user_profiles")
