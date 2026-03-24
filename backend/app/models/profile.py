"""UserProfile model — standing configuration from onboarding."""

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class UserProfile(Base):
    __tablename__ = "user_profiles"

    profile_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    linkedin_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    target_titles: Mapped[list] = mapped_column(JSON, default=list)  # ["Senior PM", ...]
    target_industries: Mapped[list] = mapped_column(JSON, default=list)
    seniority_level: Mapped[str] = mapped_column(String(64), default="IC")  # IC | Leadership | Either
    employment_type: Mapped[str] = mapped_column(String(64), default="Full-time")
    emphasis_skills: Mapped[list] = mapped_column(JSON, default=list)
    exclusions: Mapped[list] = mapped_column(JSON, default=list)
    preferred_tone: Mapped[str] = mapped_column(String(64), default="Formal")
    max_bullets_per_role: Mapped[int] = mapped_column(default=5)
    min_bullets_per_role: Mapped[int] = mapped_column(default=3)
    page_limit: Mapped[int] = mapped_column(
        Integer, default=2
    )  # target resume length in pages for generation budgeting
    bullet_preserve_threshold: Mapped[Optional[int]] = mapped_column(
        Integer, nullable=True
    )  # None = always rewrite; if set (1–100), bullets at/above score keep bank text
    static_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    export_doc_title_template: Mapped[Optional[str]] = mapped_column(
        String(256), nullable=True
    )  # None = legacy Google Doc title format
    model_config_overrides: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # Q&A Generator — global tone (applies to all applications)
    qa_tone_source: Mapped[str] = mapped_column(String(32), default="preset")  # writing_sample | preset
    qa_tone_preset: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # concise | balanced | ...
    qa_writing_sample: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    qa_tone_profile: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    # Global baseline resume (PDF/DOCX) — used when an application has use_baseline_comparison enabled
    baseline_original_filename: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    baseline_file_path: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    baseline_extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    # Relationships
    bullet_bank_entries: Mapped[list["BulletBankEntry"]] = relationship(
        "BulletBankEntry", back_populates="profile", cascade="all, delete-orphan"
    )
    skills_bank_entries: Mapped[list["SkillsBankEntry"]] = relationship(
        "SkillsBankEntry", back_populates="profile", cascade="all, delete-orphan"
    )
    few_shot_examples: Mapped[list["FewShotExample"]] = relationship(
        "FewShotExample", back_populates="profile", cascade="all, delete-orphan"
    )
    applications: Mapped[list["Application"]] = relationship(
        "Application", back_populates="profile", cascade="all, delete-orphan"
    )
